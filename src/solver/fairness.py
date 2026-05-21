"""Fairness optimization for nurse scheduling."""
from dataclasses import dataclass
from typing import List

from src.models import ScheduleResult


@dataclass
class FairnessMetrics:
    """Fairness metrics for a schedule."""
    nurse_night_counts: dict[str, int]
    total_nights: int
    avg_nights: float
    variance: float
    max_diff: int
    min_nights: int
    max_nights: int


def compute_nurse_night_counts(
    results: List[ScheduleResult],
    nurse_ids: List[str],
    night_shift_ids: List[str],
) -> dict[str, int]:
    """
    Compute the number of night shifts each nurse was assigned.

    Args:
        results: List of schedule results
        nurse_ids: List of all nurse IDs
        night_shift_ids: List of shift IDs that are night shifts

    Returns:
        Dictionary mapping nurse_id to number of night shifts assigned
    """
    night_counts = {nid: 0 for nid in nurse_ids}
    for result in results:
        if result.shift_id in night_shift_ids:
            if result.nurse_id in night_counts:
                night_counts[result.nurse_id] += 1
    return night_counts


def compute_fairness_metrics(
    results: List[ScheduleResult],
    nurse_ids: List[str],
    night_shift_ids: List[str],
) -> FairnessMetrics:
    """
    Compute fairness metrics for night shift distribution.

    Args:
        results: List of schedule results
        nurse_ids: List of all nurse IDs
        night_shift_ids: List of shift IDs that are night shifts

    Returns:
        FairnessMetrics with variance and distribution statistics
    """
    night_counts = compute_nurse_night_counts(results, nurse_ids, night_shift_ids)

    total_nights = sum(night_counts.values())
    n_nurses = len(nurse_ids)

    if n_nurses == 0:
        return FairnessMetrics(
            nurse_night_counts={},
            total_nights=0,
            avg_nights=0.0,
            variance=0.0,
            max_diff=0,
            min_nights=0,
            max_nights=0,
        )

    avg_nights = total_nights / n_nurses

    # Compute variance
    variance = sum((count - avg_nights) ** 2 for count in night_counts.values()) / n_nurses

    counts_list = list(night_counts.values())
    min_nights = min(counts_list) if counts_list else 0
    max_nights = max(counts_list) if counts_list else 0
    max_diff = max_nights - min_nights

    return FairnessMetrics(
        nurse_night_counts=night_counts,
        total_nights=total_nights,
        avg_nights=avg_nights,
        variance=variance,
        max_diff=max_diff,
        min_nights=min_nights,
        max_nights=max_nights,
    )


def evaluate_fairness_score(metrics: FairnessMetrics) -> float:
    """
    Evaluate overall fairness score (0-1, higher is better).

    Score is computed as 1 - (normalized_variance), where variance is
    normalized by the theoretical maximum variance.

    Args:
        metrics: FairnessMetrics from compute_fairness_metrics

    Returns:
        Fairness score between 0 and 1
    """
    if metrics.avg_nights == 0:
        return 1.0  # No night shifts = perfectly fair

    # Theoretical max variance occurs when all night shifts are分配 to one nurse
    # and others have 0. Max variance = (n-1) * avg^2 for the loaded nurse
    # But we normalize differently: max possible variance given total nights
    n_nurses = len(metrics.nurse_night_counts)
    if n_nurses <= 1:
        return 1.0

    # Max variance occurs when distribution is most uneven
    # Given total_nights distributed among n_nurses, max variance is bounded
    max_possible_variance = metrics.avg_nights ** 2 * (n_nurses - 1) / n_nurses

    if max_possible_variance == 0:
        return 1.0

    normalized_variance = min(metrics.variance / max_possible_variance, 1.0)
    return 1.0 - normalized_variance


def is_fair_distribution(metrics: FairnessMetrics, max_allowed_diff: int = 2) -> bool:
    """
    Check if the distribution is fair (within max_allowed_diff).

    Args:
        metrics: FairnessMetrics from compute_fairness_metrics
        max_allowed_diff: Maximum allowed difference between min and max night counts

    Returns:
        True if distribution is fair
    """
    return metrics.max_diff <= max_allowed_diff