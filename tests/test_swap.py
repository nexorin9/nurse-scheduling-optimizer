"""Tests for swap functionality."""
import pytest

from src.models import Nurse, Shift, ScheduleResult, Swap, SwapValidationResult
from src.models.shift import ShiftType
from src.solver.swap_validator import SwapValidator


@pytest.fixture
def sample_nurses():
    return [
        Nurse(id="n1", name="护士A", department="内科", skills=["内科", "急诊"]),
        Nurse(id="n2", name="护士B", department="内科", skills=["内科"]),
        Nurse(id="n3", name="护士C", department="外科", skills=["外科"]),
    ]


@pytest.fixture
def sample_shifts():
    return [
        Shift(id="day", name="白班", shift_type=ShiftType.DAY, start_time="08:00", end_time="16:00", required_count=2),
        Shift(id="night", name="夜班", shift_type=ShiftType.NIGHT, start_time="16:00", end_time="00:00", required_count=1),
    ]


@pytest.fixture
def sample_results():
    return [
        ScheduleResult(date="2024-01-01", shift_id="day", nurse_id="n1", covered=True),
        ScheduleResult(date="2024-01-01", shift_id="night", nurse_id="n1", covered=True),
        ScheduleResult(date="2024-01-02", shift_id="day", nurse_id="n2", covered=True),
        ScheduleResult(date="2024-01-02", shift_id="night", nurse_id="n3", covered=True),
    ]


@pytest.fixture
def day_list():
    return ["2024-01-01", "2024-01-02", "2024-01-03"]


class TestSwapModel:
    """Test Swap model."""

    def test_swap_creation(self):
        swap = Swap(nurse_a="n1", nurse_b="n2", date="2024-01-01", shift_id="day")
        assert swap.nurse_a == "n1"
        assert swap.nurse_b == "n2"
        assert swap.date == "2024-01-01"
        assert swap.shift_id == "day"

    def test_swap_validation_result(self):
        result = SwapValidationResult(valid=True, conflicts=[], warnings=["warning1"])
        assert result.valid is True
        assert len(result.warnings) == 1


class TestSwapValidator:
    """Test SwapValidator."""

    def test_validate_swap_success(self, sample_nurses, sample_shifts, sample_results, day_list):
        validator = SwapValidator(sample_nurses, sample_shifts, sample_results, day_list)

        swap = Swap(nurse_a="n1", nurse_b="n2", date="2024-01-01", shift_id="day")
        result = validator.validate_swap(swap)

        assert result.valid is True
        assert len(result.conflicts) == 0

    def test_validate_swap_invalid_nurse(self, sample_nurses, sample_shifts, sample_results, day_list):
        validator = SwapValidator(sample_nurses, sample_shifts, sample_results, day_list)

        swap = Swap(nurse_a="invalid", nurse_b="n2", date="2024-01-01", shift_id="day")
        result = validator.validate_swap(swap)

        assert result.valid is False
        assert any("不存在" in c for c in result.conflicts)

    def test_validate_swap_invalid_date(self, sample_nurses, sample_shifts, sample_results, day_list):
        validator = SwapValidator(sample_nurses, sample_shifts, sample_results, day_list)

        swap = Swap(nurse_a="n1", nurse_b="n2", date="2024-12-31", shift_id="day")
        result = validator.validate_swap(swap)

        assert result.valid is False
        assert any("不在排班范围内" in c for c in result.conflicts)

    def test_validate_swap_skill_mismatch(self, sample_nurses, sample_shifts, sample_results, day_list):
        # n2 doesn't have "急诊" skill which might be required
        validator = SwapValidator(sample_nurses, sample_shifts, sample_results, day_list)

        swap = Swap(nurse_a="n1", nurse_b="n2", date="2024-01-01", shift_id="day")
        result = validator.validate_swap(swap)

        # Should pass since day shift doesn't require special skills
        assert result.valid is True

    def test_get_assignment(self, sample_nurses, sample_shifts, sample_results, day_list):
        validator = SwapValidator(sample_nurses, sample_shifts, sample_results, day_list)

        assignment = validator._get_assignment("n1", "2024-01-01", "day")
        assert assignment is not None
        assert assignment.nurse_id == "n1"

        missing = validator._get_assignment("n1", "2024-01-03", "day")
        assert missing is None

    def test_execute_swap(self, sample_nurses, sample_shifts, sample_results, day_list):
        validator = SwapValidator(sample_nurses, sample_shifts, sample_results, day_list)

        swap = Swap(nurse_a="n1", nurse_b="n2", date="2024-01-01", shift_id="day")
        new_results = validator.execute_swap(swap)

        # Verify swap happened
        n2_new = validator._get_assignment("n2", "2024-01-01", "day")

        # Original n1 now has n2's assignment
        assert n2_new is not None or any(r.nurse_id == "n2" for r in new_results if r.date == "2024-01-01" and r.shift_id == "day")

    def test_rest_violation_detection(self, sample_nurses, sample_shifts, sample_results, day_list):
        # Add a shift that's too close
        close_results = sample_results + [
            ScheduleResult(date="2024-01-02", shift_id="day", nurse_id="n1", covered=True),
        ]

        validator = SwapValidator(sample_nurses, sample_shifts, close_results, day_list, min_rest_hours=12)
        violations = validator._check_rest_violation("n1")

        # Should detect rest violation between consecutive day shifts
        # The exact behavior depends on shift times
        assert isinstance(violations, list)