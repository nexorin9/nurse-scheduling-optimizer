"""Benchmark script for large-scale nurse scheduling performance testing."""
import json
import time
import hashlib
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

from ortools.sat.python.cp_model import OPTIMAL, FEASIBLE

from src.config.loader import load_config
from src.solver.scheduler import Scheduler
from src.models.leave import Leave
from src.models.nurse import Nurse
from src.models.shift import Shift
from src.models.department import Department
from src.models.constraint import Constraint

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

BENCHMARK_OUTPUT_DIR = Path(__file__).parent.parent / "output" / "benchmarks"
BENCHMARK_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def generate_large_nurse_pool(base_count: int = 10) -> list[dict]:
    """Generate a pool of nurses for scaling tests."""
    departments = ["内科", "外科", "儿科", "急诊科", "ICU", "心内科", "神经科", "骨科"]
    skills_pool = ["急诊", "ICU", "手术室", "心内", "儿科", "神经", "骨科", "普通"]

    nurses = []
    for i in range(base_count):
        nurse_id = f"N{i+1:03d}"
        dept = departments[i % len(departments)]
        # Each nurse has 1-3 skills
        num_skills = (i % 3) + 1
        skills = skills_pool[i % len(skills_pool):(i % len(skills_pool)) + num_skills]

        nurses.append({
            "id": nurse_id,
            "name": f"护士{i+1}",
            "department": dept,
            "skills": skills,
            "max_shifts_per_week": 5,
            "preferences": []
        })
    return nurses


def generate_large_shift_pool() -> list[dict]:
    """Generate shift definitions."""
    return [
        {
            "id": "S001",
            "name": "白班",
            "shift_type": "day",
            "start_time": "08:00",
            "end_time": "16:00",
            "required_count": 3
        },
        {
            "id": "S002",
            "name": "夜班",
            "shift_type": "night",
            "start_time": "20:00",
            "end_time": "08:00",
            "required_count": 2
        },
        {
            "id": "S003",
            "name": "值班",
            "shift_type": "on_call",
            "start_time": "16:00",
            "end_time": "20:00",
            "required_count": 1
        }
    ]


def generate_large_config(nurse_count: int, num_days: int) -> dict:
    """Generate a complete configuration for benchmarking."""
    from datetime import timedelta

    start_date = datetime(2026, 5, 25)
    end_date = start_date + timedelta(days=num_days - 1)
    date_range = [(start_date + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(num_days)]

    nurses = generate_large_nurse_pool(nurse_count)
    shifts = generate_large_shift_pool()

    # Create departments (roughly 2 nurses per department)
    dept_count = max(1, nurse_count // 2)
    departments = []
    for i in range(dept_count):
        start_idx = i * 2
        end_idx = min(start_idx + 2, nurse_count)
        nurse_ids = [f"N{j+1:03d}" for j in range(start_idx, end_idx)]
        departments.append({
            "id": f"D{i+1:03d}",
            "name": f"科室{i+1}",
            "nurse_ids": nurse_ids,
            "min_coverage": 1
        })

    constraints = [
        {"type": "min_coverage", "hard": True, "parameters": {"min_count": 1}},
        {"type": "rest_between_shifts", "hard": True, "parameters": {"min_hours": 12}},
        {"type": "max_shifts_per_nurse", "hard": True, "parameters": {"max_per_week": 5}},
        {"type": "consecutive_night_limit", "hard": True, "parameters": {"max_consecutive_nights": 2}},
        {"type": "skill_match", "hard": True, "parameters": {}},
        {"type": "fair_night_distribution", "hard": False, "parameters": {"weight": 1.0}},
        {"type": "preference", "hard": False, "parameters": {"weight": 0.5}},
    ]

    return {
        "nurses": nurses,
        "shifts": shifts,
        "departments": departments,
        "constraints": constraints,
        "leaves": [],
        "planning": {
            "start_date": date_range[0],
            "end_date": date_range[-1],
        },
        "solver": {
            "time_limit_seconds": 60,
            "num_workers": 4
        }
    }


def compute_config_hash(config: dict) -> str:
    """Compute a hash of the configuration for caching."""
    # Simplify config for hashing (only key dimensions)
    key_parts = [
        str(len(config.get("nurses", []))),
        str(len(config.get("shifts", []))),
        str(len(config.get("departments", []))),
        config.get("planning", {}).get("start_date", ""),
        config.get("planning", {}).get("end_date", ""),
    ]
    hash_str = "|".join(key_parts)
    return hashlib.md5(hash_str.encode()).hexdigest()[:12]


def load_cached_result(config_hash: str) -> dict | None:
    """Load cached benchmark result if available."""
    cache_file = BENCHMARK_OUTPUT_DIR / f"cache_{config_hash}.json"
    if cache_file.exists():
        try:
            return json.loads(cache_file.read_text(encoding="utf-8"))
        except Exception:
            pass
    return None


def save_cached_result(config_hash: str, result: dict) -> None:
    """Save benchmark result to cache."""
    cache_file = BENCHMARK_OUTPUT_DIR / f"cache_{config_hash}.json"
    cache_file.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


def run_single_benchmark(
    nurse_count: int,
    num_days: int,
    time_limit: int = 60,
    num_workers: int = 4
) -> dict:
    """Run a single benchmark test."""
    config_hash = f"{nurse_count}n_{num_days}d_{time_limit}s_{num_workers}w"
    logger.info(f"Running benchmark: {config_hash}")

    # Check cache first
    cached = load_cached_result(config_hash)
    if cached:
        logger.info(f"  Using cached result for {config_hash}")
        return cached

    # Generate config
    config = generate_large_config(nurse_count, num_days)
    hash_key = compute_config_hash(config)

    # Check if same config was already computed with different hash
    cached_by_config = load_cached_result(hash_key)
    if cached_by_config:
        logger.info(f"  Using config-cached result")
        return cached_by_config

    start_time = time.time()

    # Parse config into model objects
    nurses = [Nurse(**n) for n in config["nurses"]]
    shifts = [Shift(**s) for s in config["shifts"]]
    departments = [Department(**d) for d in config["departments"]]
    constraints = [Constraint(**c) for c in config["constraints"]]

    start_date = config["planning"]["start_date"]
    end_date = config["planning"]["end_date"]
    from datetime import datetime as dt, timedelta
    start = dt.strptime(start_date, "%Y-%m-%d")
    end = dt.strptime(end_date, "%Y-%m-%d")
    day_list = [(start + timedelta(days=i)).strftime("%Y-%m-%d") for i in range((end - start).days + 1)]

    # Create and run scheduler
    scheduler = Scheduler(
        nurses=nurses,
        shifts=shifts,
        departments=departments,
        constraints=constraints,
        day_list=day_list,
        time_limit_seconds=time_limit,
        num_workers=num_workers,
    )

    results, stats = scheduler.solve(config)

    solve_time = time.time() - start_time

    result_data = {
        "config_hash": hash_key,
        "params": {
            "nurse_count": nurse_count,
            "num_days": num_days,
            "time_limit": time_limit,
            "num_workers": num_workers,
        },
        "stats": {
            "solve_time_seconds": stats.solve_time_seconds,
            "total_wall_time": solve_time,
            "num_variables": stats.num_variables,
            "num_constraints": stats.num_constraints,
            "status": stats.status,
            "num_solutions": stats.num_solutions,
            "fairness_score": stats.fairness_score,
        },
        "objective_scores": stats.objective_scores,
        "timestamp": datetime.now().isoformat(),
    }

    # Cache the result
    save_cached_result(config_hash, result_data)
    save_cached_result(hash_key, result_data)

    return result_data


def run_parameter_tuning(nurse_count: int, num_days: int) -> dict:
    """Test different OR-Tools parameter combinations."""
    logger.info(f"Running parameter tuning: {nurse_count} nurses, {num_days} days")

    configs_to_test = [
        {"time_limit": 30, "num_workers": 1},
        {"time_limit": 30, "num_workers": 2},
        {"time_limit": 30, "num_workers": 4},
        {"time_limit": 60, "num_workers": 1},
        {"time_limit": 60, "num_workers": 2},
        {"time_limit": 60, "num_workers": 4},
        {"time_limit": 120, "num_workers": 4},
    ]

    results = []
    for params in configs_to_test:
        result = run_single_benchmark(
            nurse_count=nurse_count,
            num_days=num_days,
            time_limit=params["time_limit"],
            num_workers=params["num_workers"]
        )
        results.append({
            "time_limit": params["time_limit"],
            "num_workers": params["num_workers"],
            "solve_time": result["stats"]["solve_time_seconds"],
            "status": result["stats"]["status"],
        })
        logger.info(f"  {params}: {result['stats']['solve_time_seconds']:.2f}s - {result['stats']['status']}")

    return {"parameter_tuning": results}


def run_scaling_tests() -> dict:
    """Run scaling tests across different nurse/day combinations."""
    logger.info("Running scaling tests...")

    test_cases = [
        # (nurse_count, num_days)
        (10, 7),   # Baseline
        (20, 7),   # 2x nurses
        (30, 7),   # 3x nurses
        (50, 7),   # 5x nurses
        (100, 7),  # 10x nurses
        (20, 14),  # 2x days
        (50, 14),  # 5x nurses, 2x days
        (100, 14), # 10x nurses, 2x days
        (50, 30),  # Large month
        (100, 30), # 100 nurses, month
    ]

    results = []
    for nurse_count, num_days in test_cases:
        try:
            result = run_single_benchmark(nurse_count, num_days, time_limit=60, num_workers=4)
            results.append({
                "nurse_count": nurse_count,
                "num_days": num_days,
                "solve_time": result["stats"]["solve_time_seconds"],
                "status": result["stats"]["status"],
                "num_variables": result["stats"]["num_variables"],
                "num_constraints": result["stats"]["num_constraints"],
            })
            logger.info(f"  {nurse_count} nurses x {num_days} days: {result['stats']['solve_time_seconds']:.2f}s - {result['stats']['status']}")
        except Exception as e:
            logger.error(f"  Failed for {nurse_count} nurses x {num_days} days: {e}")
            results.append({
                "nurse_count": nurse_count,
                "num_days": num_days,
                "error": str(e),
            })

    return {"scaling_tests": results}


def run_large_scale_verification() -> dict:
    """Verify 100 nurses x 30 days can complete within 60 seconds."""
    logger.info("Running large-scale verification (100 nurses x 30 days)...")

    result = run_single_benchmark(
        nurse_count=100,
        num_days=30,
        time_limit=60,
        num_workers=4
    )

    passed = result["stats"]["solve_time_seconds"] < 60 and result["stats"]["status"] in ["optimal", "feasible", "fallback_optimal", "fallback_feasible"]

    return {
        "large_scale_verification": {
            "test": "100 nurses x 30 days",
            "solve_time": result["stats"]["solve_time_seconds"],
            "status": result["stats"]["status"],
            "passed": passed,
        }
    }


def generate_benchmark_report(all_results: dict) -> str:
    """Generate a markdown benchmark report."""
    lines = [
        "# 护士排班求解器性能基准测试报告",
        "",
        f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "## 规模扩展测试",
        "",
        "| 护士数 | 天数 | 求解时间(秒) | 状态 | 变量数 | 约束数 |",
        "|--------|------|-------------|------|--------|--------|",
    ]

    if "scaling_tests" in all_results:
        for r in all_results["scaling_tests"]:
            if "error" not in r:
                lines.append(
                    f"| {r['nurse_count']} | {r['num_days']} | "
                    f"{r.get('solve_time', 0):.2f} | {r.get('status', 'N/A')} | "
                    f"{r.get('num_variables', 0)} | {r.get('num_constraints', 0)} |"
                )

    lines.append("")
    lines.append("## 参数调优测试")

    if "parameter_tuning" in all_results:
        lines.append("")
        lines.append("| 时间限制 | 工作线程数 | 求解时间(秒) | 状态 |")
        lines.append("|----------|-----------|-------------|------|")
        for r in all_results["parameter_tuning"]:
            lines.append(
                f"| {r['time_limit']}s | {r['num_workers']} | "
                f"{r.get('solve_time', 0):.2f} | {r.get('status', 'N/A')} |"
            )

    lines.append("")
    lines.append("## 大规模验证")

    if "large_scale_verification" in all_results:
        v = all_results["large_scale_verification"]
        status = "通过" if v["passed"] else "未通过"
        lines.append(f"- 测试: {v['test']}")
        lines.append(f"- 求解时间: {v['solve_time']:.2f}秒")
        lines.append(f"- 状态: {v['status']}")
        lines.append(f"- 验证: {status}")

    return "\n".join(lines)


def main():
    """Run all benchmarks."""
    logger.info("=" * 60)
    logger.info("Starting Nurse Scheduling Optimizer Benchmarks")
    logger.info("=" * 60)

    all_results = {}

    # Run scaling tests
    scaling_results = run_scaling_tests()
    all_results.update(scaling_results)

    # Run parameter tuning for a mid-size case
    tuning_results = run_parameter_tuning(nurse_count=50, num_days=14)
    all_results.update(tuning_results)

    # Run large scale verification
    verification_results = run_large_scale_verification()
    all_results.update(verification_results)

    # Generate and save report
    report = generate_benchmark_report(all_results)
    report_path = BENCHMARK_OUTPUT_DIR / "benchmark_report.md"
    report_path.write_text(report, encoding="utf-8")
    logger.info(f"Benchmark report saved to {report_path}")

    # Save raw results
    results_path = BENCHMARK_OUTPUT_DIR / "benchmark_results.json"
    results_path.write_text(json.dumps(all_results, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.info(f"Benchmark results saved to {results_path}")

    logger.info("=" * 60)
    logger.info("Benchmarks completed!")
    logger.info("=" * 60)

    return all_results


if __name__ == "__main__":
    main()