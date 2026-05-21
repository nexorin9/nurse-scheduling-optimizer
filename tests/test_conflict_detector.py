"""Tests for conflict detector."""
import pytest
from src.models import Nurse, Shift, Department, Constraint, ConstraintType
from src.validator.conflict_detector import ConflictDetector, detect_conflicts


@pytest.fixture
def sample_nurses():
    return [
        Nurse(id="N1", name="护士1", department="D1", skills=["emergency"]),
        Nurse(id="N2", name="护士2", department="D1", skills=["icu"]),
        Nurse(id="N3", name="护士3", department="D1", skills=["emergency", "icu"]),
        Nurse(id="N4", name="护士4", department="D2", skills=["general"]),
        Nurse(id="N5", name="护士5", department="D2", skills=["general"]),
    ]


@pytest.fixture
def sample_shifts():
    return [
        Shift(
            id="S1", name="白班", shift_type="day",
            start_time="08:00", end_time="16:00", required_count=2
        ),
        Shift(
            id="S2", name="夜班", shift_type="night",
            start_time="20:00", end_time="04:00", required_count=2
        ),
    ]


@pytest.fixture
def sample_departments():
    return [
        Department(id="D1", name="内科", nurse_ids=["N1", "N2", "N3"], min_coverage=2),
        Department(id="D2", name="外科", nurse_ids=["N4", "N5"], min_coverage=1),
    ]


@pytest.fixture
def sample_constraints():
    return [
        Constraint(type=ConstraintType.MIN_COVERAGE, parameters={"min_count": 2}, hard=True),
        Constraint(type=ConstraintType.REST_BETWEEN_SHIFTS, parameters={"min_rest_hours": 12}, hard=True),
        Constraint(type=ConstraintType.MAX_SHIFTS_PER_NURSE, parameters={"max_shifts": 10}, hard=True),
    ]


@pytest.fixture
def sample_days():
    return ["2024-01-01", "2024-01-02", "2024-01-03"]


class TestConflictDetector:
    def test_no_conflicts(self, sample_nurses, sample_shifts, sample_departments, sample_constraints, sample_days):
        """Should pass when configuration is valid."""
        detector = ConflictDetector(
            sample_nurses, sample_shifts, sample_departments,
            sample_constraints, sample_days
        )
        report = detector.check_all()
        assert not report.has_conflicts

    def test_all_nurses_exempted(self, sample_shifts, sample_departments, sample_constraints, sample_days):
        """Should detect when all nurses are exempted."""
        nurses = [
            Nurse(id="N1", name="护士1", department="D1", exempted=True),
            Nurse(id="N2", name="护士2", department="D1", exempted=True),
        ]
        detector = ConflictDetector(
            nurses, sample_shifts, sample_departments,
            sample_constraints, sample_days
        )
        report = detector.check_all()
        assert report.has_conflicts
        assert any("豁免" in issue for issue in report.coverage_issues)

    def test_insufficient_nurse_coverage(self, sample_shifts, sample_departments, sample_constraints, sample_days):
        """Should detect insufficient nurse coverage."""
        nurses = [
            Nurse(id="N1", name="护士1", department="D1"),
        ]
        detector = ConflictDetector(
            nurses, sample_shifts, sample_departments,
            sample_constraints, sample_days
        )
        report = detector.check_all()
        assert report.has_conflicts
        assert any("不足" in issue for issue in report.coverage_issues)

    def test_skill_mismatch(self, sample_nurses, sample_departments, sample_constraints, sample_days):
        """Should detect when nurses lack required skills."""
        shifts = [
            Shift(
                id="S1", name="急诊班", shift_type="day",
                start_time="08:00", end_time="16:00", required_count=3,
                required_skills=["emergency", "trauma"]
            ),
        ]
        detector = ConflictDetector(
            sample_nurses, shifts, sample_departments,
            sample_constraints, sample_days
        )
        report = detector.check_all()
        assert report.has_conflicts
        assert any("技能" in issue for issue in report.coverage_issues)

    def test_conflicting_exempt_and_leave(self, sample_nurses, sample_shifts, sample_departments, sample_days):
        """Should detect conflicting exemption and leave requests."""
        constraints = [
            Constraint(type=ConstraintType.EXEMPTION, parameters={"exempted_nurse_ids": ["N1"]}, hard=True),
            Constraint(type=ConstraintType.LEAVE, parameters={"leave_requests": [{"nurse_id": "N1"}]}, hard=True),
        ]
        detector = ConflictDetector(
            sample_nurses, sample_shifts, sample_departments,
            constraints, sample_days
        )
        report = detector.check_all()
        assert report.has_conflicts
        assert any("豁免" in c and "请假" in c for c in report.constraint_conflicts)

    def test_empty_days(self, sample_nurses, sample_shifts, sample_departments, sample_constraints):
        """Should detect empty days list."""
        detector = ConflictDetector(
            sample_nurses, sample_shifts, sample_departments,
            sample_constraints, []
        )
        report = detector.check_all()
        assert report.has_conflicts

    def test_suggestions_provided(self, sample_nurses, sample_shifts, sample_departments, sample_constraints, sample_days):
        """Should provide suggestions for fixing conflicts."""
        nurses = [Nurse(id="N1", name="护士1", department="D1")]
        detector = ConflictDetector(
            nurses, sample_shifts, sample_departments,
            sample_constraints, sample_days
        )
        report = detector.check_all()
        assert report.has_conflicts
        assert len(report.suggestions) > 0

    def test_format_report(self, sample_nurses, sample_shifts, sample_departments, sample_constraints, sample_days):
        """Should format report correctly."""
        detector = ConflictDetector(
            sample_nurses, sample_shifts, sample_departments,
            sample_constraints, sample_days
        )
        report = detector.check_all()
        formatted = report.format_report()
        assert "✓" in formatted or "✗" in formatted

    def test_consecutive_night_limit_zero(self, sample_nurses, sample_shifts, sample_departments, sample_days):
        """Should detect infeasible consecutive night limit of zero."""
        constraints = [
            Constraint(type=ConstraintType.CONSECUTIVE_NIGHT_LIMIT, parameters={"max_consecutive_nights": 0}, hard=True),
        ]
        detector = ConflictDetector(
            sample_nurses, sample_shifts, sample_departments,
            constraints, sample_days
        )
        report = detector.check_all()
        assert report.has_conflicts
        assert any("连续夜班" in msg for msg in report.infeasible_constraints)

    def test_detect_conflicts_convenience_function(self, sample_nurses, sample_shifts, sample_departments, sample_constraints, sample_days):
        """Test the convenience function."""
        report = detect_conflicts(
            sample_nurses, sample_shifts, sample_departments,
            sample_constraints, sample_days
        )
        assert isinstance(report.has_conflicts, bool)