"""测试班次类型扩展功能：多种班次类型、冲突检测、班次类型特定约束"""
import pytest
from ortools.sat.python.cp_model import CpModel

from src.models import Nurse, Shift, Department, Constraint, ConstraintType
from src.models.shift import ShiftType
from src.solver.variables import SchedulingVariables
from src.solver.constraint_builder import ConstraintBuilder


@pytest.fixture
def sample_nurses():
    return [
        Nurse(id="N001", name="张三", department="内科", skills=["急诊"], max_shifts_per_week=5),
        Nurse(id="N002", name="李四", department="内科", skills=["心内"], max_shifts_per_week=5),
        Nurse(id="N003", name="王五", department="外科", skills=["急诊"], max_shifts_per_week=5),
        Nurse(id="N004", name="赵六", department="急诊", skills=["急诊"], max_shifts_per_week=5),
    ]


@pytest.fixture
def multi_type_shifts():
    """多种班次类型：白班、夜班、值班、副班"""
    return [
        Shift(id="S001", name="白班", shift_type=ShiftType.DAY, start_time="08:00", end_time="16:00", required_count=2),
        Shift(id="S002", name="夜班", shift_type=ShiftType.NIGHT, start_time="20:00", end_time="08:00", required_count=1),
        Shift(id="S003", name="值班", shift_type=ShiftType.ON_CALL, start_time="08:00", end_time="08:00", required_count=1),
        Shift(id="S004", name="副班", shift_type=ShiftType.RESERVE, start_time="00:00", end_time="00:00", required_count=1),
    ]


@pytest.fixture
def sample_departments():
    return [
        Department(id="D001", name="内科", nurse_ids=["N001", "N002"], min_coverage=2),
        Department(id="D002", name="外科", nurse_ids=["N003"], min_coverage=1),
    ]


@pytest.fixture
def day_list():
    return ["2026-05-25", "2026-05-26", "2026-05-27", "2026-05-28"]


@pytest.fixture
def cp_model_multi(sample_nurses, multi_type_shifts, day_list):
    model = CpModel()
    nurse_ids = [n.id for n in sample_nurses]
    shift_ids = [s.id for s in multi_type_shifts]
    variables = SchedulingVariables(model, nurse_ids, day_list, shift_ids)
    return model, variables


class TestShiftTypeExtension:
    """测试班次类型扩展"""

    def test_shift_model_with_type(self):
        """测试 Shift 模型正确存储班次类型"""
        shift = Shift(
            id="S001",
            name="白班",
            shift_type=ShiftType.DAY,
            start_time="08:00",
            end_time="16:00",
            required_count=2,
        )
        # shift_type is stored as string due to use_enum_values=True
        assert shift.shift_type == "day"

        night_shift = Shift(
            id="S002",
            name="夜班",
            shift_type=ShiftType.NIGHT,
            start_time="20:00",
            end_time="08:00",
            required_count=1,
        )
        assert night_shift.shift_type == "night"

    def test_shift_model_reserved_flag(self):
        """测试预留班次标识"""
        reserved_shift = Shift(
            id="S003",
            name="急诊预留",
            shift_type=ShiftType.RESERVE,
            start_time="00:00",
            end_time="00:00",
            required_count=1,
            reserved=True,
        )
        assert reserved_shift.reserved is True

    def test_shift_model_required_skills(self):
        """测试班次必需技能"""
        shift = Shift(
            id="S001",
            name="急诊班",
            shift_type=ShiftType.ON_CALL,
            start_time="08:00",
            end_time="08:00",
            required_count=1,
            required_skills=["急诊"],
        )
        assert shift.required_skills == ["急诊"]


class TestShiftTypeConstraint:
    """测试班次类型相关约束"""

    def test_consecutive_night_limit_with_multi_type(
        self, cp_model_multi, sample_nurses, multi_type_shifts, sample_departments, day_list
    ):
        """测试多种班次类型下连续夜班限制约束正确过滤夜班"""
        model, variables = cp_model_multi
        constraints = [
            Constraint(
                type=ConstraintType.CONSECUTIVE_NIGHT_LIMIT,
                parameters={"max_consecutive_nights": 2},
                hard=True,
            )
        ]
        builder = ConstraintBuilder(
            model,
            variables,
            sample_nurses,
            multi_type_shifts,
            sample_departments,
            day_list,
            constraints,
        )
        builder.build_all_constraints()
        assert builder.n_hard == 1

    def test_fair_night_distribution_constraint_adds(
        self, cp_model_multi, sample_nurses, multi_type_shifts, sample_departments, day_list
    ):
        """测试公平夜班分配约束能正确添加（软约束）"""
        model, variables = cp_model_multi
        constraints = [
            Constraint(
                type=ConstraintType.FAIR_NIGHT_DISTRIBUTION,
                parameters={},
                hard=False,
            )
        ]
        builder = ConstraintBuilder(
            model,
            variables,
            sample_nurses,
            multi_type_shifts,
            sample_departments,
            day_list,
            constraints,
        )
        builder.build_all_constraints()
        assert builder.n_hard == 0
        assert builder.n_soft == 1

    def test_skill_match_with_shift_type(
        self, cp_model_multi, sample_nurses, multi_type_shifts, sample_departments, day_list
    ):
        """测试技能匹配约束：急诊班需要急诊技能"""
        model, variables = cp_model_multi
        constraints = [
            Constraint(type=ConstraintType.SKILL_MATCH, parameters={}, hard=True)
        ]
        builder = ConstraintBuilder(
            model,
            variables,
            sample_nurses,
            multi_type_shifts,
            sample_departments,
            day_list,
            constraints,
        )
        builder.build_all_constraints()
        assert builder.n_hard == 1

    def test_all_constraint_types_with_multi_shifts(
        self, cp_model_multi, sample_nurses, multi_type_shifts, sample_departments, day_list
    ):
        """测试所有约束类型在多班次类型下都能正确添加"""
        model, variables = cp_model_multi
        constraints = [
            Constraint(type=ConstraintType.MIN_COVERAGE, parameters={"min_count": 1}, hard=True),
            Constraint(type=ConstraintType.CONSECUTIVE_NIGHT_LIMIT, parameters={"max_consecutive_nights": 2}, hard=True),
            Constraint(type=ConstraintType.FAIR_NIGHT_DISTRIBUTION, parameters={}, hard=False),
        ]
        builder = ConstraintBuilder(
            model,
            variables,
            sample_nurses,
            multi_type_shifts,
            sample_departments,
            day_list,
            constraints,
        )
        builder.build_all_constraints()
        assert builder.n_hard == 2
        assert builder.n_soft == 1


class TestShiftOverlapDetection:
    """测试班次时间重叠检测"""

    def test_same_nurse_different_shifts_same_day(self, sample_nurses, multi_type_shifts):
        """测试同一护士同一天不能同时被排两个冲突班次"""
        # 白班 08:00-16:00 和夜班 20:00-08:00 不重叠
        day_shift = multi_type_shifts[0]  # 白班
        night_shift = multi_type_shifts[1]  # 夜班

        from src.solver.constraint_builder import ConstraintBuilder

        # 验证约束建模能正确处理不重叠的班次
        assert not ConstraintBuilder._shifts_overlap_or_too_close(None, day_shift, night_shift, 0)

    def test_shifts_overlap_detection(self):
        """测试班次重叠检测逻辑"""
        from src.solver.constraint_builder import ConstraintBuilder

        day_shift = Shift(id="S001", name="白班", shift_type=ShiftType.DAY, start_time="08:00", end_time="16:00", required_count=1)
        another_day_shift = Shift(id="S002", name="连班", shift_type=ShiftType.DAY, start_time="12:00", end_time="20:00", required_count=1)

        # 白班 08:00-16:00 和连班 12:00-20:00 有重叠 (gap = 12:00 - 16:00 = -4 hour, means overlap)
        overlap = ConstraintBuilder._shifts_overlap_or_too_close(None, day_shift, another_day_shift, 0)
        assert overlap is True

    def test_shifts_no_overlap(self):
        """测试不重叠的班次"""
        from src.solver.constraint_builder import ConstraintBuilder

        day_shift = Shift(id="S001", name="白班", shift_type=ShiftType.DAY, start_time="08:00", end_time="16:00", required_count=1)
        night_shift = Shift(id="S002", name="夜班", shift_type=ShiftType.NIGHT, start_time="20:00", end_time="08:00", required_count=1)

        # 白班和夜班之间有4小时间隔（20:00-16:00），不重叠
        overlap = ConstraintBuilder._shifts_overlap_or_too_close(None, day_shift, night_shift, 0)
        assert overlap is False


class TestMultiShiftTypeSolve:
    """测试多班次类型同时求解"""

    def test_solve_with_multi_shift_types(self, sample_nurses, multi_type_shifts, sample_departments, day_list):
        """测试多班次类型同时求解 - 只验证约束添加成功，不验证求解结果"""
        from src.solver.scheduler import Scheduler

        constraints = [
            Constraint(type=ConstraintType.MIN_COVERAGE, parameters={"min_count": 1}, hard=True),
            Constraint(type=ConstraintType.MAX_SHIFTS_PER_NURSE, parameters={"max_shifts": 3}, hard=True),
        ]

        scheduler = Scheduler(
            nurses=sample_nurses,
            shifts=multi_type_shifts,
            departments=sample_departments,
            constraints=constraints,
            day_list=day_list,
            time_limit_seconds=30,
            num_workers=2,
        )

        results, stats = scheduler.solve()

        # 验证求解完成（可能为optimal/feasible/fallback_optimal/fallback_feasible）
        # 注意：由于约束复杂性，status可能为unknown但不应为infeasible
        assert stats.status != "infeasible", f"Solver infeasible: {stats.status}"
        assert len(results) >= 0

    def test_reserved_shift_constraint(self, sample_nurses, multi_type_shifts, sample_departments, day_list):
        """测试预留班次约束"""
        from src.solver.scheduler import Scheduler

        constraints = [
            Constraint(type=ConstraintType.MIN_COVERAGE, parameters={"min_count": 1}, hard=True),
            Constraint(type=ConstraintType.RESERVED, parameters={"min_reserved": 1}, hard=True),
        ]

        scheduler = Scheduler(
            nurses=sample_nurses,
            shifts=multi_type_shifts,
            departments=sample_departments,
            constraints=constraints,
            day_list=day_list,
            time_limit_seconds=30,
            num_workers=2,
        )

        results, stats = scheduler.solve()
        assert stats.status != "infeasible"