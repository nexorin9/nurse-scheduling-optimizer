"""Scheduler engine using OR-Tools CP-SAT for nurse scheduling."""
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

from ortools.sat.python.cp_model import CpModel, CpSolver, CpSolverSolutionCallback, OPTIMAL, FEASIBLE, INFEASIBLE, MODEL_INVALID

from src.models import Nurse, Shift, Department, Constraint, ScheduleResult
from src.models.objective import ObjectiveWeight, ObjectiveScore, compute_weighted_score
from src.solver.variables import SchedulingVariables
from src.solver.constraint_builder import ConstraintBuilder
from src.solver.fairness import compute_fairness_metrics, evaluate_fairness_score

logger = logging.getLogger(__name__)


class SolveStats:
    """Statistics from a solve run."""

    def __init__(self):
        self.solve_time_seconds: float = 0.0
        self.num_variables: int = 0
        self.num_constraints: int = 0
        self.objective_value: float = 0.0
        self.status: str = "unknown"
        self.num_solutions: int = 0
        self.fairness_score: float = 0.0
        self.night_shift_distribution: dict[str, int] = {}
        self.objective_scores: dict[str, float] = {}


class SolutionCallback(CpSolverSolutionCallback):
    """Callback to collect solutions during solve."""

    def __init__(self, variables: SchedulingVariables):
        super().__init__()
        self.variables = variables
        self.solution_count = 0

    def on_solution_callback(self) -> None:
        self.solution_count += 1


class Scheduler:
    """OR-Tools CP-SAT based scheduler."""

    def __init__(
        self,
        nurses: list[Nurse],
        shifts: list[Shift],
        departments: list[Department],
        constraints: list[Constraint],
        day_list: list[str],
        time_limit_seconds: int = 30,
        num_workers: int = 4,
        objective_weights: dict[str, float] | None = None,
    ):
        self.nurses = nurses
        self.shifts = shifts
        self.departments = departments
        self.constraints = constraints
        self.day_list = day_list
        self.time_limit_seconds = time_limit_seconds
        self.num_workers = num_workers

        self.nurse_ids = [n.id for n in nurses]
        self.shift_ids = [s.id for s in shifts]

        # Default objective weights: coverage=10, fairness=8, preferences=6
        self.objective_weights = objective_weights or {
            "coverage": 10.0,
            "fairness": 8.0,
            "preferences": 6.0,
        }

        self.stats = SolveStats()

    def solve(self, config: dict[str, Any] | None = None) -> tuple[list[ScheduleResult], SolveStats]:
        """
        Solve the scheduling problem.

        Returns:
            Tuple of (list of ScheduleResult, SolveStats)
        """
        logger.info("Creating CP-SAT model...")
        start_time = datetime.now()

        # Extract objective weights from config if provided
        if config is not None and "objectives" in config:
            obj_config = config.get("objectives", {})
            self.objective_weights = {
                "coverage": obj_config.get("coverage", 10.0),
                "fairness": obj_config.get("fairness", 8.0),
                "preferences": obj_config.get("preferences", 6.0),
            }

        model = CpModel()
        variables = SchedulingVariables(
            model, self.nurse_ids, self.day_list, self.shift_ids
        )

        builder = ConstraintBuilder(
            model,
            variables,
            self.nurses,
            self.shifts,
            self.departments,
            self.day_list,
            self.constraints,
        )
        builder.build_all_constraints()

        self.stats.num_variables = len(variables.x) * variables.n_days * variables.n_shifts
        stats_output = model.ModelStats()
        try:
            lines = stats_output.split('\n')
            for line in lines:
                if '#kLinear2' in line or 'linear' in line.lower():
                    parts = line.split(':')
                    if len(parts) > 1:
                        self.stats.num_constraints = int(parts[1].strip().split()[0])
                        break
            if self.stats.num_constraints == 0:
                self.stats.num_constraints = sum(1 for _ in lines if 'constraint' in line.lower())
        except Exception:
            self.stats.num_constraints = 0

        logger.info(
            f"Model created: {self.stats.num_variables} variables, "
            f"{self.stats.num_constraints} constraints"
        )

        solver = CpSolver()
        solver.parameters.max_time_in_seconds = self.time_limit_seconds
        solver.parameters.num_workers = self.num_workers
        solver.parameters.log_search_progress = True

        callback = SolutionCallback(variables)

        logger.info("Starting solver...")
        solver_status = solver.Solve(model, callback)

        self.stats.solve_time_seconds = (datetime.now() - start_time).total_seconds()
        self.stats.num_solutions = callback.solution_count

        if solver_status == OPTIMAL:
            self.stats.status = "optimal"
        elif solver_status == FEASIBLE:
            self.stats.status = "feasible"
        elif solver_status == INFEASIBLE:
            self.stats.status = "infeasible"
        elif solver_status == MODEL_INVALID:
            self.stats.status = "invalid"
        else:
            self.stats.status = "unknown"

        logger.info(
            f"Solver finished: status={self.stats.status}, "
            f"time={self.stats.solve_time_seconds:.2f}s, "
            f"solutions={self.stats.num_solutions}"
        )

        results = self._parse_solution(solver, variables, solver_status)

        # Compute fairness metrics
        night_shift_ids = [
            s.id for s in self.shifts
            if str(s.shift_type) == "night"
        ]
        if night_shift_ids and results:
            metrics = compute_fairness_metrics(results, self.nurse_ids, night_shift_ids)
            self.stats.fairness_score = evaluate_fairness_score(metrics)
            self.stats.night_shift_distribution = metrics.nurse_night_counts
            logger.info(
                f"Fairness score: {self.stats.fairness_score:.2f}, "
                f"night distribution: {metrics.nurse_night_counts}"
            )

        # Compute multi-objective scores
        self._compute_objective_scores(results, variables, solver)

        if solver_status == INFEASIBLE or solver_status == MODEL_INVALID:
            logger.warning("No solution found, attempting fallback...")
            results = self._fallback_solve(variables, builder)

            # Compute fairness metrics for fallback solution too
            if night_shift_ids and results:
                metrics = compute_fairness_metrics(results, self.nurse_ids, night_shift_ids)
                self.stats.fairness_score = evaluate_fairness_score(metrics)
                self.stats.night_shift_distribution = metrics.nurse_night_counts

            # Recompute objective scores for fallback
            self._compute_objective_scores(results, variables, solver)

        return results, self.stats

    def _parse_solution(
        self, solver: CpSolver, variables: SchedulingVariables, solver_status=None
    ) -> list[ScheduleResult]:
        """Parse solver solution into ScheduleResult list."""
        results: list[ScheduleResult] = []

        if solver_status is None:
            solver_status = OPTIMAL  # Assume optimal if not provided

        if solver_status != OPTIMAL and solver_status != FEASIBLE:
            return results

        for n, nurse_id in enumerate(self.nurse_ids):
            for d, day in enumerate(self.day_list):
                for s, shift_id in enumerate(self.shift_ids):
                    if solver.Value(variables.x[n][d][s]) == 1:
                        results.append(
                            ScheduleResult(
                                date=day,
                                shift_id=shift_id,
                                nurse_id=nurse_id,
                                covered=True,
                            )
                        )

        return results

    def _fallback_solve(
        self,
        variables: SchedulingVariables,
        builder: ConstraintBuilder,
    ) -> list[ScheduleResult]:
        """
        Fallback strategy when hard constraints are infeasible.
        Relaxes soft constraints and tries again.
        """
        logger.info("Attempting fallback: relaxing soft constraints...")

        soft_constraints = [c for c in builder.constraints if not c.hard]
        for constraint in soft_constraints:
            builder.constraints.remove(constraint)

        model = CpModel()
        new_variables = SchedulingVariables(
            model, self.nurse_ids, self.day_list, self.shift_ids
        )
        new_builder = ConstraintBuilder(
            model,
            new_variables,
            self.nurses,
            self.shifts,
            self.departments,
            self.day_list,
            builder.constraints,
        )
        new_builder.build_all_constraints()

        solver = CpSolver()
        solver.parameters.max_time_in_seconds = self.time_limit_seconds
        solver.parameters.num_workers = self.num_workers

        callback = SolutionCallback(new_variables)
        fallback_status = solver.Solve(model, callback)

        if fallback_status == OPTIMAL:
            self.stats.status = "fallback_optimal"
        elif fallback_status == FEASIBLE:
            self.stats.status = "fallback_feasible"
        elif fallback_status == INFEASIBLE:
            self.stats.status = "fallback_infeasible"
        else:
            self.stats.status = "fallback_unknown"

        logger.info(f"Fallback solver status: {self.stats.status}")

        return self._parse_solution(solver, new_variables, fallback_status)

    def _compute_objective_scores(
        self,
        results: list[ScheduleResult],
        variables: SchedulingVariables,
        solver: CpSolver,
    ) -> None:
        """Compute multi-objective scores after solving.

        Args:
            results: Schedule results
            variables: Scheduling variables
            solver: CP-SAT solver instance
        """
        # 1. Coverage rate: what percentage of required coverage is met
        total_required = sum(
            shift.required_count * len(self.day_list)
            for shift in self.shifts
        )
        total_assigned = len(results)
        coverage_rate = total_assigned / total_required if total_required > 0 else 0.0

        # 2. Fairness score (already computed)
        fairness_score = self.stats.fairness_score

        # 3. Preference satisfaction rate
        preference_satisfied = 0
        preference_total = 0
        for n, nurse in enumerate(self.nurses):
            for pref in nurse.preferences:
                if pref.date in self.day_list and pref.shift_id in self.shift_ids:
                    preference_total += 1
                    day_idx = self.day_list.index(pref.date)
                    shift_idx = self.shift_ids.index(pref.shift_id)
                    if solver.Value(variables.x[n][day_idx][shift_idx]) == 1:
                        preference_satisfied += 1
        preference_rate = preference_satisfied / preference_total if preference_total > 0 else 0.0

        # Store scores
        self.stats.objective_scores = {
            "coverage_rate": coverage_rate,
            "fairness_score": fairness_score,
            "preference_rate": preference_rate,
        }

        # Compute weighted overall score
        scores = ObjectiveScore(
            coverage_rate=coverage_rate,
            fairness_score=fairness_score,
            preference_rate=preference_rate,
        )
        weights = ObjectiveWeight(
            coverage=self.objective_weights.get("coverage", 10.0),
            fairness=self.objective_weights.get("fairness", 8.0),
            preferences=self.objective_weights.get("preferences", 6.0),
        )
        overall = compute_weighted_score(weights, scores)
        self.stats.objective_scores["overall_score"] = overall

        logger.info(
            f"Objective scores: coverage={coverage_rate:.2f}, "
            f"fairness={fairness_score:.2f}, preference={preference_rate:.2f}, "
            f"overall={overall:.2f}"
        )

    def export_results(
        self,
        results: list[ScheduleResult],
        output_path: Path | str,
        format: str = "csv",
    ) -> None:
        """Export scheduling results to file."""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        if format == "csv":
            self._export_csv(results, output_path)
        elif format == "json":
            self._export_json(results, output_path)
        else:
            raise ValueError(f"Unknown export format: {format}")

        logger.info(f"Results exported to {output_path}")

    def _export_csv(self, results: list[ScheduleResult], path: Path) -> None:
        """Export results to CSV."""
        lines = ["date,shift_id,nurse_id,covered"]
        for r in results:
            lines.append(f"{r.date},{r.shift_id},{r.nurse_id},{r.covered}")
        path.write_text("\n".join(lines), encoding="utf-8")

    def _export_json(self, results: list[ScheduleResult], path: Path) -> None:
        """Export results to JSON."""
        import json

        data = [r.model_dump() for r in results]
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def solve_scheduling(
    nurses: list[Nurse],
    shifts: list[Shift],
    departments: list[Department],
    constraints: list[Constraint],
    day_list: list[str],
    time_limit_seconds: int = 30,
    num_workers: int = 4,
    objective_weights: dict[str, float] | None = None,
) -> tuple[list[ScheduleResult], SolveStats]:
    """Convenience function to solve scheduling problem."""
    scheduler = Scheduler(
        nurses=nurses,
        shifts=shifts,
        departments=departments,
        constraints=constraints,
        day_list=day_list,
        time_limit_seconds=time_limit_seconds,
        num_workers=num_workers,
        objective_weights=objective_weights,
    )
    return scheduler.solve()