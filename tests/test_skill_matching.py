import pytest
from ortools.sat.python.cp_model import CpModel

from src.models import Nurse, Shift, Department, Constraint, ConstraintType
from src.solver.variables import SchedulingVariables
from src.solver.constraint_builder import ConstraintBuilder


@pytest.fixture
def nurses_with_skills():
    return [
        Nurse(id="N001", name="张三", department="内科", skills=["急诊", "心肺复苏"], max_shifts_per_week=5),
        Nurse(id="N002", name="李四", department="内科", skills=["心内"], max_shifts_per_week=5),
        Nurse(id="N003", name="王五", department="外科", skills=["急诊"], max_shifts_per_week=5),
        Nurse(id="N004", name="赵六", department="外科", skills=[], max_shifts_per_week=5),
    ]


@pytest.fixture
def shifts_with_skills():
    return [
        Shift(id="S001", name="白班", shift_type="day", start_time="08:00", end_time="16:00", required_count=2, required_skills=[]),
        Shift(id="S002", name="急诊夜班", shift_type="night", start_time="20:00", end_time="08:00", required_count=1, required_skills=["急诊"]),
        Shift(id="S003", name="心内班", shift_type="day", start_time="08:00", end_time="16:00", required_count=1, required_skills=["心内"]),
    ]


@pytest.fixture
def departments():
    return [
        Department(id="D001", name="内科", nurse_ids=["N001", "N002"], min_coverage=2),
        Department(id="D002", name="外科", nurse_ids=["N003", "N004"], min_coverage=2),
    ]


@pytest.fixture
def day_list():
    return ["2026-05-25", "2026-05-26"]


@pytest.fixture
def cp_model_with_vars(nurses_with_skills, shifts_with_skills, day_list):
    model = CpModel()
    nurse_ids = [n.id for n in nurses_with_skills]
    shift_ids = [s.id for s in shifts_with_skills]
    variables = SchedulingVariables(model, nurse_ids, day_list, shift_ids)
    return model, variables


class TestSkillMatching:
    def test_skill_match_constraint_added(self, cp_model_with_vars, nurses_with_skills, shifts_with_skills, departments, day_list):
        """验证：技能匹配约束被正确添加到模型"""
        model, variables = cp_model_with_vars
        constraints = [
            Constraint(type=ConstraintType.SKILL_MATCH, parameters={}, hard=True),
            Constraint(type=ConstraintType.MIN_COVERAGE, parameters={"min_count": 1}, hard=True),
        ]
        builder = ConstraintBuilder(
            model, variables, nurses_with_skills, shifts_with_skills, departments, day_list, constraints
        )
        builder.build_all_constraints()
        assert builder.n_hard == 2

    def test_constraint_builder_counts_skill_match(self, cp_model_with_vars, nurses_with_skills, shifts_with_skills, departments, day_list):
        """验证：技能匹配约束计数正确"""
        model, variables = cp_model_with_vars
        constraints = [
            Constraint(type=ConstraintType.SKILL_MATCH, parameters={}, hard=True),
        ]
        builder = ConstraintBuilder(
            model, variables, nurses_with_skills, shifts_with_skills, departments, day_list, constraints
        )
        builder.build_all_constraints()
        assert builder.n_hard == 1
        assert builder.n_soft == 0

    def test_skill_match_constraint_with_empty_skills(self, cp_model_with_vars, nurses_with_skills, departments, day_list):
        """验证：护士没有技能时约束正常处理"""
        shifts_no_skills = [
            Shift(id="S001", name="白班", shift_type="day", start_time="08:00", end_time="16:00", required_count=2, required_skills=[]),
        ]
        model = CpModel()
        nurse_ids = [n.id for n in nurses_with_skills]
        shift_ids = [s.id for s in shifts_no_skills]
        variables = SchedulingVariables(model, nurse_ids, day_list, shift_ids)

        constraints = [
            Constraint(type=ConstraintType.SKILL_MATCH, parameters={}, hard=True),
            Constraint(type=ConstraintType.MIN_COVERAGE, parameters={"min_count": 1}, hard=True),
        ]
        builder = ConstraintBuilder(
            model, variables, nurses_with_skills, shifts_no_skills, departments, day_list, constraints
        )
        builder.build_all_constraints()
        # 没有班次需要技能，所有护士都可以排所有班次
        assert builder.n_hard == 2

    def test_skill_match_with_multiple_required_skills(self, cp_model_with_vars, nurses_with_skills, departments, day_list):
        """验证：需要多个技能的班次约束正确处理"""
        shifts_multi = [
            Shift(id="S001", name="白班", shift_type="day", start_time="08:00", end_time="16:00", required_count=1, required_skills=[]),
            Shift(id="S004", name="复合班", shift_type="day", start_time="08:00", end_time="16:00", required_count=1, required_skills=["急诊", "心肺复苏"]),
        ]
        model = CpModel()
        nurse_ids = [n.id for n in nurses_with_skills]
        shift_ids = [s.id for s in shifts_multi]
        variables = SchedulingVariables(model, nurse_ids, day_list, shift_ids)

        constraints = [
            Constraint(type=ConstraintType.SKILL_MATCH, parameters={}, hard=True),
            Constraint(type=ConstraintType.MIN_COVERAGE, parameters={"min_count": 1}, hard=True),
        ]
        builder = ConstraintBuilder(
            model, variables, nurses_with_skills, shifts_multi, departments, day_list, constraints
        )
        builder.build_all_constraints()
        assert builder.n_hard == 2