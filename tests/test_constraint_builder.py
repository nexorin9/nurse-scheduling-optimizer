import pytest
from ortools.sat.python.cp_model import CpModel

from src.models import Nurse, Shift, Department, Constraint, ConstraintType
from src.solver.variables import SchedulingVariables
from src.solver.constraint_builder import ConstraintBuilder


@pytest.fixture
def sample_nurses():
    return [
        Nurse(id="N001", name="张三", department="内科", skills=["急诊"], max_shifts_per_week=5),
        Nurse(id="N002", name="李四", department="内科", skills=["心内"], max_shifts_per_week=5),
        Nurse(id="N003", name="王五", department="外科", skills=["急诊"], max_shifts_per_week=5),
    ]


@pytest.fixture
def sample_shifts():
    return [
        Shift(id="S001", name="白班", shift_type="day", start_time="08:00", end_time="16:00", required_count=2),
        Shift(id="S002", name="夜班", shift_type="night", start_time="20:00", end_time="08:00", required_count=1),
    ]


@pytest.fixture
def sample_departments():
    return [
        Department(id="D001", name="内科", nurse_ids=["N001", "N002"], min_coverage=2),
        Department(id="D002", name="外科", nurse_ids=["N003"], min_coverage=1),
    ]


@pytest.fixture
def day_list():
    return ["2026-05-25", "2026-05-26", "2026-05-27"]


@pytest.fixture
def cp_model(sample_nurses, sample_shifts, day_list):
    model = CpModel()
    nurse_ids = [n.id for n in sample_nurses]
    shift_ids = [s.id for s in sample_shifts]
    variables = SchedulingVariables(model, nurse_ids, day_list, shift_ids)
    return model, variables


class TestConstraintBuilder:
    def test_constraint_builder_init(self, cp_model, sample_nurses, sample_shifts, sample_departments, day_list):
        model, variables = cp_model
        constraints = [
            Constraint(type=ConstraintType.MIN_COVERAGE, parameters={"min_count": 1}, hard=True)
        ]
        builder = ConstraintBuilder(
            model, variables, sample_nurses, sample_shifts, sample_departments, day_list, constraints
        )
        assert builder.n_hard == 0
        builder.build_all_constraints()
        assert builder.n_hard == 1
        assert builder.n_soft == 0

    def test_min_coverage_constraint(self, cp_model, sample_nurses, sample_shifts, sample_departments, day_list):
        """测试每班次最少人数覆盖约束"""
        model, variables = cp_model
        constraints = [
            Constraint(type=ConstraintType.MIN_COVERAGE, parameters={"min_count": 1}, hard=True)
        ]
        builder = ConstraintBuilder(
            model, variables, sample_nurses, sample_shifts, sample_departments, day_list, constraints
        )
        builder.build_all_constraints()
        assert builder.n_hard == 1

    def test_max_shifts_constraint(self, cp_model, sample_nurses, sample_shifts, sample_departments, day_list):
        """测试最大班次约束"""
        model, variables = cp_model
        constraints = [
            Constraint(type=ConstraintType.MAX_SHIFTS_PER_NURSE, parameters={"max_shifts": 3}, hard=True)
        ]
        builder = ConstraintBuilder(
            model, variables, sample_nurses, sample_shifts, sample_departments, day_list, constraints
        )
        builder.build_all_constraints()
        assert builder.n_hard == 1

    def test_exemption_constraint(self, cp_model, sample_nurses, sample_shifts, sample_departments, day_list):
        """测试豁免约束"""
        model, variables = cp_model
        constraints = [
            Constraint(type=ConstraintType.EXEMPTION, parameters={"exempted_nurse_ids": ["N001"]}, hard=True)
        ]
        builder = ConstraintBuilder(
            model, variables, sample_nurses, sample_shifts, sample_departments, day_list, constraints
        )
        builder.build_all_constraints()
        assert builder.n_hard == 1

    def test_skill_match_constraint(self, cp_model, sample_nurses, sample_shifts, sample_departments, day_list):
        """测试技能匹配约束"""
        model, variables = cp_model
        constraints = [
            Constraint(type=ConstraintType.SKILL_MATCH, parameters={}, hard=True)
        ]
        builder = ConstraintBuilder(
            model, variables, sample_nurses, sample_shifts, sample_departments, day_list, constraints
        )
        builder.build_all_constraints()
        assert builder.n_hard == 1

    def test_consecutive_night_limit_constraint(self, cp_model, sample_nurses, sample_shifts, sample_departments, day_list):
        """测试连续夜班限制约束"""
        model, variables = cp_model
        constraints = [
            Constraint(type=ConstraintType.CONSECUTIVE_NIGHT_LIMIT, parameters={"max_consecutive_nights": 2}, hard=True)
        ]
        builder = ConstraintBuilder(
            model, variables, sample_nurses, sample_shifts, sample_departments, day_list, constraints
        )
        builder.build_all_constraints()
        assert builder.n_hard == 1

    def test_leave_constraint(self, cp_model, sample_nurses, sample_shifts, sample_departments, day_list):
        """测试假期约束"""
        model, variables = cp_model
        constraints = [
            Constraint(
                type=ConstraintType.LEAVE,
                parameters={"leave_requests": [{"nurse_id": "N001", "start_date": "2026-05-25", "end_date": "2026-05-25"}]},
                hard=True
            )
        ]
        builder = ConstraintBuilder(
            model, variables, sample_nurses, sample_shifts, sample_departments, day_list, constraints
        )
        builder.build_all_constraints()
        assert builder.n_hard == 1

    def test_reserved_constraint(self, cp_model, sample_nurses, sample_shifts, sample_departments, day_list):
        """测试预留约束"""
        shifts_with_reserved = [
            Shift(id="S001", name="白班", shift_type="day", start_time="08:00", end_time="16:00", required_count=2),
            Shift(id="S002", name="急诊预留", shift_type="night", start_time="20:00", end_time="08:00", required_count=1, reserved=True),
        ]
        model, variables = cp_model
        constraints = [
            Constraint(type=ConstraintType.RESERVED, parameters={"min_reserved": 1}, hard=True)
        ]
        builder = ConstraintBuilder(
            model, variables, sample_nurses, shifts_with_reserved, sample_departments, day_list, constraints
        )
        builder.build_all_constraints()
        assert builder.n_hard == 1

    def test_multiple_constraints(self, cp_model, sample_nurses, sample_shifts, sample_departments, day_list):
        """测试多个约束同时添加"""
        model, variables = cp_model
        constraints = [
            Constraint(type=ConstraintType.MIN_COVERAGE, parameters={"min_count": 1}, hard=True),
            Constraint(type=ConstraintType.MAX_SHIFTS_PER_NURSE, parameters={"max_shifts": 3}, hard=True),
            Constraint(type=ConstraintType.EXEMPTION, parameters={"exempted_nurse_ids": ["N001"]}, hard=True),
        ]
        builder = ConstraintBuilder(
            model, variables, sample_nurses, sample_shifts, sample_departments, day_list, constraints
        )
        builder.build_all_constraints()
        assert builder.n_hard == 3
        assert builder.n_soft == 0