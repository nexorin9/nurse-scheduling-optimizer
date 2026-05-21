from src.models.nurse import Nurse, Preference
from src.models.shift import Shift, ShiftType
from src.models.department import Department
from src.models.constraint import Constraint, ConstraintType
from src.models.schedule_result import ScheduleResult


class TestNurse:
    def test_nurse_creation(self):
        nurse = Nurse(
            id="N001",
            name="张三",
            department="内科",
            skills=["急诊", "心内"],
            max_shifts_per_week=5,
        )
        assert nurse.id == "N001"
        assert nurse.name == "张三"
        assert nurse.department == "内科"
        assert nurse.skills == ["急诊", "心内"]
        assert nurse.max_shifts_per_week == 5

    def test_nurse_with_preferences(self):
        pref = Preference(date="2026-05-22", shift_id="S001", weight=2.0)
        nurse = Nurse(
            id="N002",
            name="李四",
            department="外科",
            preferences=[pref],
        )
        assert len(nurse.preferences) == 1
        assert nurse.preferences[0].date == "2026-05-22"


class TestShift:
    def test_shift_creation(self):
        shift = Shift(
            id="S001",
            name="白班",
            start_time="08:00",
            end_time="16:00",
            required_count=3,
        )
        assert shift.id == "S001"
        assert shift.shift_type == ShiftType.DAY

    def test_shift_with_skills(self):
        shift = Shift(
            id="S002",
            name="急诊夜班",
            shift_type=ShiftType.NIGHT,
            start_time="20:00",
            end_time="08:00",
            required_count=2,
            required_skills=["急诊"],
        )
        assert shift.required_skills == ["急诊"]


class TestDepartment:
    def test_department_creation(self):
        dept = Department(
            id="D001",
            name="内科",
            nurse_ids=["N001", "N002"],
            min_coverage=2,
        )
        assert dept.id == "D001"
        assert len(dept.nurse_ids) == 2


class TestConstraint:
    def test_constraint_creation(self):
        constraint = Constraint(
            type=ConstraintType.MIN_COVERAGE,
            parameters={"min_count": 2},
            hard=True,
        )
        assert constraint.type == ConstraintType.MIN_COVERAGE
        assert constraint.hard is True


class TestScheduleResult:
    def test_schedule_result_creation(self):
        result = ScheduleResult(
            date="2026-05-22",
            shift_id="S001",
            nurse_id="N001",
            covered=True,
        )
        assert result.date == "2026-05-22"
        assert result.covered is True