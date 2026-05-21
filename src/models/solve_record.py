"""Solve record model for tracking scheduling history."""
from datetime import datetime

from pydantic import BaseModel, Field


class SolveStatsRecord(BaseModel):
    """Serialized solve stats for history."""

    solve_time_seconds: float = 0.0
    num_variables: int = 0
    num_constraints: int = 0
    objective_value: float = 0.0
    status: str = "unknown"
    num_solutions: int = 0
    fairness_score: float = 0.0
    night_shift_distribution: dict[str, int] = Field(default_factory=dict)


class SolveRecord(BaseModel):
    """Record of a scheduling solve operation."""

    timestamp: str = Field(..., description="时间戳，ISO格式")
    config_path: str = Field(..., description="配置文件路径")
    result_count: int = Field(..., description="排班结果数量")
    stats: SolveStatsRecord = Field(..., description="求解统计")
    duration_days: int = Field(..., description="排班周期天数")
    num_nurses: int = Field(..., description="护士数量")
    num_shifts: int = Field(..., description="班次数量")
    notes: str = Field(default="", description="备注")

    @classmethod
    def create(
        cls,
        config_path: str,
        stats: "SolveStatsRecord",
        duration_days: int,
        num_nurses: int,
        num_shifts: int,
        notes: str = "",
    ) -> "SolveRecord":
        """Create a new solve record with current timestamp."""
        return cls(
            timestamp=datetime.now().isoformat(),
            config_path=config_path,
            result_count=stats.num_solutions,
            stats=stats,
            duration_days=duration_days,
            num_nurses=num_nurses,
            num_shifts=num_shifts,
            notes=notes,
        )


class HistoryCompareResult(BaseModel):
    """Result of comparing two solve records."""

    record_a: SolveRecord
    record_b: SolveRecord
    time_diff: float = Field(..., description="求解时间差异（秒）")
    solution_count_diff: int = Field(..., description="解数量差异")
    status_a: str
    status_b: str
    fairness_score_diff: float = Field(..., description="公平性评分差异")
    coverage_a: int = Field(..., description="记录A覆盖数")
    coverage_b: int = Field(..., description="记录B覆盖数")
    coverage_diff: int = Field(..., description="覆盖数差异")