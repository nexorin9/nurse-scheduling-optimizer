"""Tests for fairness optimization module."""
import pytest

from src.models import ScheduleResult
from src.solver.fairness import (
    compute_nurse_night_counts,
    compute_fairness_metrics,
    evaluate_fairness_score,
    is_fair_distribution,
)


@pytest.fixture
def sample_results():
    """Sample schedule results for testing."""
    return [
        # Day 1 - Night shifts
        ScheduleResult(date="2026-05-25", shift_id="S002", nurse_id="N001", covered=True),
        ScheduleResult(date="2026-05-25", shift_id="S001", nurse_id="N002", covered=True),
        # Day 2 - Night shifts
        ScheduleResult(date="2026-05-26", shift_id="S002", nurse_id="N002", covered=True),
        ScheduleResult(date="2026-05-26", shift_id="S001", nurse_id="N003", covered=True),
        # Day 3 - Night shifts
        ScheduleResult(date="2026-05-27", shift_id="S002", nurse_id="N001", covered=True),
        ScheduleResult(date="2026-05-27", shift_id="S001", nurse_id="N003", covered=True),
    ]


@pytest.fixture
def nurse_ids():
    return ["N001", "N002", "N003"]


@pytest.fixture
def night_shift_ids():
    return ["S002"]  # S002 is night shift


class TestComputeNurseNightCounts:
    def test_counts_night_shifts_only(self, sample_results, nurse_ids, night_shift_ids):
        """Test that only night shifts are counted."""
        counts = compute_nurse_night_counts(sample_results, nurse_ids, night_shift_ids)

        assert counts["N001"] == 2  # Two night shifts
        assert counts["N002"] == 1  # One night shift
        assert counts["N003"] == 0  # No night shifts (N003 only did day shifts)

    def test_empty_results(self, nurse_ids, night_shift_ids):
        """Test with empty results."""
        counts = compute_nurse_night_counts([], nurse_ids, night_shift_ids)

        assert counts == {"N001": 0, "N002": 0, "N003": 0}

    def test_all_nurses_get_shifts(self, nurse_ids, night_shift_ids):
        """Test with all nurses getting night shifts."""
        results = [
            ScheduleResult(date="2026-05-25", shift_id="S002", nurse_id="N001", covered=True),
            ScheduleResult(date="2026-05-25", shift_id="S002", nurse_id="N002", covered=True),
            ScheduleResult(date="2026-05-25", shift_id="S002", nurse_id="N003", covered=True),
        ]
        counts = compute_nurse_night_counts(results, nurse_ids, night_shift_ids)

        assert counts == {"N001": 1, "N002": 1, "N003": 1}


class TestComputeFairnessMetrics:
    def test_metrics_calculation(self, sample_results, nurse_ids, night_shift_ids):
        """Test fairness metrics are computed correctly."""
        metrics = compute_fairness_metrics(sample_results, nurse_ids, night_shift_ids)

        assert metrics.total_nights == 3
        assert metrics.nurse_night_counts == {"N001": 2, "N002": 1, "N003": 0}
        assert metrics.avg_nights == pytest.approx(1.0, rel=0.01)

    def test_variance_calculation(self, sample_results, nurse_ids, night_shift_ids):
        """Test variance is computed correctly."""
        metrics = compute_fairness_metrics(sample_results, nurse_ids, night_shift_ids)

        # Variance = ((2-1)^2 + (1-1)^2 + (0-1)^2) / 3 = (1 + 0 + 1) / 3 = 0.667
        assert metrics.variance == pytest.approx(0.667, rel=0.1)

    def test_max_diff(self, sample_results, nurse_ids, night_shift_ids):
        """Test max difference between min and max."""
        metrics = compute_fairness_metrics(sample_results, nurse_ids, night_shift_ids)

        assert metrics.max_diff == 2  # N001 has 2, N003 has 0

    def test_empty_results(self, nurse_ids, night_shift_ids):
        """Test with no night shifts at all."""
        day_results = [
            ScheduleResult(date="2026-05-25", shift_id="S001", nurse_id="N001", covered=True),
            ScheduleResult(date="2026-05-25", shift_id="S001", nurse_id="N002", covered=True),
        ]
        metrics = compute_fairness_metrics(day_results, nurse_ids, night_shift_ids)

        assert metrics.total_nights == 0
        assert metrics.avg_nights == 0.0
        assert metrics.variance == 0.0
        assert metrics.max_diff == 0


class TestEvaluateFairnessScore:
    def test_perfect_fairness(self, nurse_ids, night_shift_ids):
        """Test perfect fairness score."""
        # All nurses have exactly 1 night shift
        results = [
            ScheduleResult(date="2026-05-25", shift_id="S002", nurse_id="N001", covered=True),
            ScheduleResult(date="2026-05-25", shift_id="S002", nurse_id="N002", covered=True),
            ScheduleResult(date="2026-05-25", shift_id="S002", nurse_id="N003", covered=True),
        ]
        metrics = compute_fairness_metrics(results, nurse_ids, night_shift_ids)
        score = evaluate_fairness_score(metrics)

        assert score == pytest.approx(1.0, rel=0.01)

    def test_very_unfair_distribution(self, nurse_ids, night_shift_ids):
        """Test very unfair distribution gets low score."""
        # All night shifts go to one nurse
        results = [
            ScheduleResult(date="2026-05-25", shift_id="S002", nurse_id="N001", covered=True),
            ScheduleResult(date="2026-05-26", shift_id="S002", nurse_id="N001", covered=True),
            ScheduleResult(date="2026-05-27", shift_id="S002", nurse_id="N001", covered=True),
        ]
        metrics = compute_fairness_metrics(results, nurse_ids, night_shift_ids)
        score = evaluate_fairness_score(metrics)

        # Very unfair, but not 0 since we normalize
        assert score < 0.5

    def test_no_night_shifts(self, nurse_ids, night_shift_ids):
        """Test no night shifts gives perfect score."""
        results = [
            ScheduleResult(date="2026-05-25", shift_id="S001", nurse_id="N001", covered=True),
        ]
        metrics = compute_fairness_metrics(results, nurse_ids, night_shift_ids)
        score = evaluate_fairness_score(metrics)

        assert score == 1.0


class TestIsFairDistribution:
    def test_fair_within_threshold(self, sample_results, nurse_ids, night_shift_ids):
        """Test distribution within threshold is fair."""
        metrics = compute_fairness_metrics(sample_results, nurse_ids, night_shift_ids)

        # max_diff is 2, so within threshold of 2
        assert is_fair_distribution(metrics, max_allowed_diff=2) is True
        # but not within threshold of 1
        assert is_fair_distribution(metrics, max_allowed_diff=1) is False

    def test_unfair_distribution(self, nurse_ids, night_shift_ids):
        """Test distribution exceeding threshold is unfair."""
        # N001 has 3, N002 has 0, N003 has 0 -> max_diff = 3
        results = [
            ScheduleResult(date="2026-05-25", shift_id="S002", nurse_id="N001", covered=True),
            ScheduleResult(date="2026-05-26", shift_id="S002", nurse_id="N001", covered=True),
            ScheduleResult(date="2026-05-27", shift_id="S002", nurse_id="N001", covered=True),
        ]
        metrics = compute_fairness_metrics(results, nurse_ids, night_shift_ids)

        assert is_fair_distribution(metrics, max_allowed_diff=2) is False