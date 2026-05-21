"""测试急诊预留机制：预留护士管理、激活、替换和覆盖验证"""
import pytest

from src.models import Nurse, Shift, Department, Constraint, ConstraintType, ScheduleResult
from src.models.shift import ShiftType
from src.solver.reserved import (
    ReservedNurseManager,
    check_reserved_coverage,
    validate_reserved_shift_requirements,
)
from src.solver.scheduler import Scheduler


@pytest.fixture
def sample_nurses():
    return [
        Nurse(id="N001", name="张三", department="内科", skills=["急诊"], max_shifts_per_week=5),
        Nurse(id="N002", name="李四", department="内科", skills=["心内"], max_shifts_per_week=5),
        Nurse(id="N003", name="王五", department="外科", skills=["急诊"], max_shifts_per_week=5),
        Nurse(id="N004", name="赵六", department="急诊", skills=["急诊"], max_shifts_per_week=5),
    ]


@pytest.fixture
def shifts_with_reserved():
    return [
        Shift(id="S001", name="白班", shift_type=ShiftType.DAY, start_time="08:00", end_time="16:00", required_count=2),
        Shift(id="S002", name="夜班", shift_type=ShiftType.NIGHT, start_time="20:00", end_time="08:00", required_count=1),
        Shift(id="S003", name="急诊预留", shift_type=ShiftType.RESERVE, start_time="00:00", end_time="00:00", required_count=2, reserved=True),
    ]


@pytest.fixture
def sample_departments():
    return [
        Department(id="D001", name="内科", nurse_ids=["N001", "N002"], min_coverage=2),
        Department(id="D002", name="外科", nurse_ids=["N003"], min_coverage=1),
        Department(id="D003", name="急诊", nurse_ids=["N004"], min_coverage=1),
    ]


@pytest.fixture
def day_list():
    return ["2026-05-25", "2026-05-26", "2026-05-27"]


class TestReservedNurseManager:
    """测试预留护士管理器"""

    def test_get_reserved_nurses(self, sample_nurses, shifts_with_reserved):
        """测试获取预留护士（具备急诊技能的护士）"""
        reserved_ids = [s.id for s in shifts_with_reserved if s.reserved]
        manager = ReservedNurseManager(sample_nurses, reserved_ids)

        reserved = manager.get_reserved_nurses()
        reserved_ids_list = [n.id for n in reserved]

        # N001和N003有急诊技能，N004也有
        assert "N001" in reserved_ids_list
        assert "N003" in reserved_ids_list
        assert "N004" in reserved_ids_list

    def test_get_available_reserved_nurse(self, sample_nurses, shifts_with_reserved, day_list):
        """测试获取可用的预留护士"""
        reserved_ids = [s.id for s in shifts_with_reserved if s.reserved]
        manager = ReservedNurseManager(sample_nurses, reserved_ids)

        # 在没有分配的情况下，预留护士可用
        available = manager.get_available_reserved_nurse("2026-05-25", "S003", [])
        assert available is not None
        assert available.id == "N001"  # 第一个急诊护士

    def test_get_available_reserved_nurse_already_assigned(self, sample_nurses, shifts_with_reserved, day_list):
        """测试已被分配的护士不能再使用"""
        reserved_ids = [s.id for s in shifts_with_reserved if s.reserved]
        manager = ReservedNurseManager(sample_nurses, reserved_ids)

        # N001已被分配
        available = manager.get_available_reserved_nurse("2026-05-25", "S003", ["N001"])
        assert available is not None
        # 应该返回另一个急诊护士
        assert available.id != "N001"

    def test_activate_reserved(self, sample_nurses, shifts_with_reserved):
        """测试激活预留护士"""
        reserved_ids = [s.id for s in shifts_with_reserved if s.reserved]
        manager = ReservedNurseManager(sample_nurses, reserved_ids)

        activation = manager.activate_reserved(
            date="2026-05-25",
            shift_id="S003",
            original_nurse_id="N002",
            reason="急诊突发情况",
        )

        assert activation.date == "2026-05-25"
        assert activation.shift_id == "S003"
        assert activation.original_nurse_id == "N002"
        assert activation.reason == "急诊突发情况"

    def test_replace_with_reserved(self, sample_nurses, shifts_with_reserved):
        """测试用预留护士替换排班结果"""
        reserved_ids = [s.id for s in shifts_with_reserved if s.reserved]
        manager = ReservedNurseManager(sample_nurses, reserved_ids)

        # 模拟已有排班结果
        schedule_results = [
            ScheduleResult(date="2026-05-25", shift_id="S001", nurse_id="N001", covered=True),
            ScheduleResult(date="2026-05-25", shift_id="S003", nurse_id="N002", covered=True),
        ]

        new_results, activation = manager.replace_with_reserved(
            schedule_results,
            date="2026-05-25",
            shift_id="S003",
        )

        # 应该成功替换为预留护士
        assert activation is not None
        # 原始N002被替换，应该激活一个急诊护士
        assert activation.original_nurse_id == "N002"
        assert activation.nurse_id != "N002"  # 被替换为预留护士

        # 验证结果中该班次的护士已被替换
        s003_result = [r for r in new_results if r.date == "2026-05-25" and r.shift_id == "S003"]
        assert len(s003_result) == 1
        # 替换后的护士应该是急诊护士
        assert new_results[1].nurse_id != "N002"

    def test_replace_non_reserved_shift(self, sample_nurses, shifts_with_reserved):
        """测试非预留班次不能被替换"""
        reserved_ids = [s.id for s in shifts_with_reserved if s.reserved]
        manager = ReservedNurseManager(sample_nurses, reserved_ids)

        schedule_results = [
            ScheduleResult(date="2026-05-25", shift_id="S001", nurse_id="N001", covered=True),
        ]

        new_results, activation = manager.replace_with_reserved(
            schedule_results,
            date="2026-05-25",
            shift_id="S001",  # 非预留班次
        )

        # 不应该进行替换
        assert activation is None
        assert new_results == schedule_results

    def test_get_activated_reserved_count(self, sample_nurses, shifts_with_reserved):
        """测试获取已激活的预留护士数量"""
        reserved_ids = [s.id for s in shifts_with_reserved if s.reserved]
        manager = ReservedNurseManager(sample_nurses, reserved_ids)

        assert manager.get_activated_reserved_count() == 0

        manager.activate_reserved("2026-05-25", "S003")
        manager.activate_reserved("2026-05-26", "S003")

        assert manager.get_activated_reserved_count() == 2
        assert manager.get_activated_reserved_count(date="2026-05-25") == 1


class TestReservedCoverage:
    """测试预留覆盖检查"""

    def test_check_reserved_coverage(self, shifts_with_reserved, day_list):
        """测试检查每天的预留覆盖情况"""
        reserved_ids = [s.id for s in shifts_with_reserved if s.reserved]

        schedule_results = [
            ScheduleResult(date="2026-05-25", shift_id="S003", nurse_id="N001", covered=True),
            ScheduleResult(date="2026-05-25", shift_id="S003", nurse_id="N003", covered=True),
            ScheduleResult(date="2026-05-26", shift_id="S003", nurse_id="N004", covered=True),
        ]

        coverage = check_reserved_coverage(schedule_results, reserved_ids, min_reserved_per_day=1)

        assert coverage["2026-05-25"] == 2
        assert coverage["2026-05-26"] == 1

    def test_validate_reserved_shift_requirements(self, sample_nurses, shifts_with_reserved, day_list):
        """测试验证预留班次是否满足最低要求"""
        schedule_results = [
            ScheduleResult(date="2026-05-25", shift_id="S003", nurse_id="N001", covered=True),
            # 2026-05-26 和 2026-05-27 没有预留 -> 应该违规
        ]

        valid, violations = validate_reserved_shift_requirements(
            schedule_results,
            shifts_with_reserved,
            min_reserved=1,
            day_list=day_list,
        )

        assert valid is False
        assert len(violations) == 2
        assert "2026-05-26" in violations[0] or "2026-05-26" in violations[1]
        assert "2026-05-27" in violations[0] or "2026-05-27" in violations[1]


class TestReservedShiftConstraint:
    """测试预留班次约束"""

    def test_solve_with_reserved_constraint(self, sample_nurses, shifts_with_reserved, sample_departments, day_list):
        """测试带预留约束的求解"""
        constraints = [
            Constraint(type=ConstraintType.MIN_COVERAGE, parameters={"min_count": 1}, hard=True),
            Constraint(type=ConstraintType.RESERVED, parameters={"min_reserved": 1}, hard=True),
        ]

        scheduler = Scheduler(
            nurses=sample_nurses,
            shifts=shifts_with_reserved,
            departments=sample_departments,
            constraints=constraints,
            day_list=day_list,
            time_limit_seconds=30,
            num_workers=2,
        )

        results, stats = scheduler.solve()

        # 验证求解完成
        assert stats.status != "infeasible", f"Solver infeasible: {stats.status}"

        # 验证预留班次有覆盖
        reserved_shift_ids = [s.id for s in shifts_with_reserved if s.reserved]
        reserved_results = [r for r in results if r.shift_id in reserved_shift_ids]
        assert len(reserved_results) > 0, "Reserved shifts should have coverage"

    def test_reserved_constraint_min_count(self, sample_nurses, shifts_with_reserved, sample_departments, day_list):
        """测试预留约束的最小人数要求"""
        constraints = [
            Constraint(type=ConstraintType.MIN_COVERAGE, parameters={"min_count": 2}, hard=True),
            Constraint(type=ConstraintType.RESERVED, parameters={"min_reserved": 2}, hard=True),
        ]

        scheduler = Scheduler(
            nurses=sample_nurses,
            shifts=shifts_with_reserved,
            departments=sample_departments,
            constraints=constraints,
            day_list=day_list,
            time_limit_seconds=30,
            num_workers=2,
        )

        results, stats = scheduler.solve()

        # 验证求解完成
        assert stats.status != "infeasible", f"Solver infeasible: {stats.status}"

        # 验证每天预留覆盖数量满足要求
        valid, violations = validate_reserved_shift_requirements(
            results,
            shifts_with_reserved,
            min_reserved=2,
        )
        # 如果有违规，打印详细信息
        if not valid:
            print(f"Violations: {violations}")
        assert valid, f"Reserved requirements not met: {violations}"