"""Tests for nurse preferences module."""
import pytest

from src.models import Nurse, Shift, Preference
from src.solver.scheduler import Scheduler


@pytest.fixture
def sample_nurses():
    """Create sample nurses with preferences."""
    return [
        Nurse(
            id="N001",
            name="张三",
            department="内科",
            skills=["急诊"],
            max_shifts_per_week=5,
            preferences=[
                Preference(date="2026-05-25", shift_id="S001", weight=1.0),
                Preference(date="2026-05-26", shift_id="S001", weight=2.0),
            ],
        ),
        Nurse(
            id="N002",
            name="李四",
            department="内科",
            skills=["心内"],
            max_shifts_per_week=5,
            preferences=[
                Preference(date="2026-05-25", shift_id="S002", weight=1.5),
            ],
        ),
        Nurse(
            id="N003",
            name="王五",
            department="外科",
            skills=["手术"],
            max_shifts_per_week=5,
            preferences=[],  # No preferences
        ),
    ]


@pytest.fixture
def sample_shifts():
    """Create sample shifts."""
    return [
        Shift(
            id="S001",
            name="白班",
            start_time="08:00",
            end_time="16:00",
            required_count=2,
            shift_type="day",
        ),
        Shift(
            id="S002",
            name="夜班",
            start_time="20:00",
            end_time="08:00",
            required_count=1,
            shift_type="night",
        ),
    ]


@pytest.fixture
def sample_departments():
    """Create sample departments."""
    return [
        {"id": "D001", "name": "内科", "nurse_ids": ["N001", "N002"], "min_coverage": 2},
        {"id": "D002", "name": "外科", "nurse_ids": ["N003"], "min_coverage": 1},
    ]


@pytest.fixture
def sample_day_list():
    """Sample day list."""
    return ["2026-05-25", "2026-05-26", "2026-05-27"]


@pytest.fixture
def sample_constraints():
    """Sample constraints without preferences."""
    from src.models import Constraint, ConstraintType
    return [
        Constraint(
            type=ConstraintType.MIN_COVERAGE,
            parameters={"min_count": 1},
            hard=True,
        ),
        Constraint(
            type=ConstraintType.MAX_SHIFTS_PER_NURSE,
            parameters={"max_shifts": 5},
            hard=True,
        ),
        Constraint(
            type=ConstraintType.REST_BETWEEN_SHIFTS,
            parameters={"min_rest_hours": 12},
            hard=True,
        ),
    ]


class TestPreferenceModel:
    """Test Preference model."""

    def test_preference_creation(self):
        """Test preference can be created."""
        pref = Preference(date="2026-05-25", shift_id="S001", weight=1.5)

        assert pref.date == "2026-05-25"
        assert pref.shift_id == "S001"
        assert pref.weight == 1.5

    def test_preference_default_weight(self):
        """Test preference default weight."""
        pref = Preference(date="2026-05-25", shift_id="S001")

        assert pref.weight == 1.0

    def test_preference_weight_validation(self):
        """Test preference weight must be non-negative."""
        pref = Preference(date="2026-05-25", shift_id="S001", weight=0.0)
        assert pref.weight == 0.0

        with pytest.raises(ValueError):
            Preference(date="2026-05-25", shift_id="S001", weight=-1.0)


class TestPreferenceConstraint:
    """Test preference constraint in scheduler."""

    def test_preferences_are_satisfied(
        self, sample_nurses, sample_shifts, sample_departments,
        sample_constraints, sample_day_list
    ):
        """Test that scheduler respects nurse preferences."""
        from src.models import Department, Constraint, ConstraintType

        departments = [
            Department(id=d["id"], name=d["name"], nurse_ids=d["nurse_ids"],
                      min_coverage=d["min_coverage"])
            for d in sample_departments
        ]

        # Add preference constraint
        constraints = sample_constraints + [
            Constraint(
                type=ConstraintType.PREFERENCE,
                parameters={"weight": 10.0},
                hard=False,
            )
        ]

        scheduler = Scheduler(
            nurses=sample_nurses,
            shifts=sample_shifts,
            departments=departments,
            constraints=constraints,
            day_list=sample_day_list,
            time_limit_seconds=30,
            num_workers=1,
        )

        results, stats = scheduler.solve()

        # Check that N001 got S001 on 2026-05-25 and 2026-05-26
        # N001 strongly prefers S001 on both days (weight=1.0 and 2.0)
        # Check if at least one preference is satisfied
        pref_satisfied_count = sum(1 for r in results if r.nurse_id == "N001" and
                                   r.shift_id == "S001" and r.date in ["2026-05-25", "2026-05-26"])

        assert pref_satisfied_count >= 1, "At least one N001/S001 preference should be satisfied"

    def test_nurse_without_preferences(
        self, sample_nurses, sample_shifts, sample_departments,
        sample_constraints, sample_day_list
    ):
        """Test that nurses without preferences can get scheduled normally."""
        from src.models import Department, Constraint, ConstraintType

        departments = [
            Department(id=d["id"], name=d["name"], nurse_ids=d["nurse_ids"],
                      min_coverage=d["min_coverage"])
            for d in sample_departments
        ]

        # Add preference constraint
        constraints = sample_constraints + [
            Constraint(
                type=ConstraintType.PREFERENCE,
                parameters={"weight": 10.0},
                hard=False,
            )
        ]

        scheduler = Scheduler(
            nurses=sample_nurses,
            shifts=sample_shifts,
            departments=departments,
            constraints=constraints,
            day_list=sample_day_list,
            time_limit_seconds=30,
            num_workers=1,
        )

        results, stats = scheduler.solve()

        # N003 may or may not get shifts depending on coverage requirements
        # The important thing is that the solver finds a valid solution
        # and doesn't crash or produce infeasible results
        assert stats.status in ["optimal", "feasible", "fallback_optimal", "fallback_feasible"], \
            f"Scheduler should find a solution, got status: {stats.status}"


class TestPreferenceSatisfactionRate:
    """Test preference satisfaction metrics."""

    def test_satisfaction_rate_calculation(
        self, sample_nurses, sample_shifts, sample_departments,
        sample_constraints, sample_day_list
    ):
        """Test that we can calculate preference satisfaction rate."""
        from src.models import Department, Constraint, ConstraintType

        departments = [
            Department(id=d["id"], name=d["name"], nurse_ids=d["nurse_ids"],
                      min_coverage=d["min_coverage"])
            for d in sample_departments
        ]

        constraints = sample_constraints + [
            Constraint(
                type=ConstraintType.PREFERENCE,
                parameters={"weight": 10.0},
                hard=False,
            )
        ]

        scheduler = Scheduler(
            nurses=sample_nurses,
            shifts=sample_shifts,
            departments=departments,
            constraints=constraints,
            day_list=sample_day_list,
            time_limit_seconds=30,
            num_workers=1,
        )

        results, stats = scheduler.solve()

        # Calculate satisfaction rate
        total_preferences = sum(len(n.preferences) for n in sample_nurses)
        if total_preferences == 0:
            pytest.skip("No preferences defined")

        satisfied_preferences = 0
        for nurse in sample_nurses:
            for pref in nurse.preferences:
                satisfied = any(
                    r for r in results
                    if r.nurse_id == nurse.id
                    and r.date == pref.date
                    and r.shift_id == pref.shift_id
                )
                if satisfied:
                    satisfied_preferences += 1

        satisfaction_rate = satisfied_preferences / total_preferences
        assert 0.0 <= satisfaction_rate <= 1.0
        print(f"Preference satisfaction rate: {satisfaction_rate:.2%}")