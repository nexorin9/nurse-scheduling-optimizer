"""Multi-objective optimization weights for nurse scheduling."""
from dataclasses import dataclass
from pydantic import BaseModel, Field


@dataclass
class ObjectiveWeight:
    """Weights for multi-objective optimization.

    Attributes:
        coverage: Weight for coverage satisfaction (0-10)
        fairness: Weight for fairness of night shift distribution (0-10)
        preferences: Weight for nurse preference satisfaction (0-10)
    """
    coverage: float = 10.0
    fairness: float = 8.0
    preferences: float = 6.0


class ObjectiveWeightConfig(BaseModel):
    """Pydantic model for objective weight configuration."""
    coverage: float = Field(default=10.0, ge=0.0, le=10.0, description="覆盖满足率权重")
    fairness: float = Field(default=8.0, ge=0.0, le=10.0, description="夜班公平性权重")
    preferences: float = Field(default=6.0, ge=0.0, le=10.0, description="护士偏好满足率权重")

    model_config = {"use_enum_values": True}


@dataclass
class ObjectiveScore:
    """Scores for each objective after solving."""
    coverage_rate: float = 0.0
    fairness_score: float = 0.0
    preference_rate: float = 0.0
    overall_score: float = 0.0


def compute_weighted_score(
    weights: ObjectiveWeight,
    scores: ObjectiveScore,
) -> float:
    """Compute weighted score from objectives.

    Args:
        weights: Objective weights
        scores: Objective scores

    Returns:
        Weighted score (0-1, higher is better)
    """
    total_weight = weights.coverage + weights.fairness + weights.preferences
    if total_weight == 0:
        return 0.0

    weighted = (
        weights.coverage * scores.coverage_rate +
        weights.fairness * scores.fairness_score +
        weights.preferences * scores.preference_rate
    ) / total_weight

    return weighted


def normalize_weighted_score(weighted: float, max_possible: float = 1.0) -> float:
    """Normalize weighted score to 0-1 range.

    Args:
        weighted: Weighted score (can be already normalized 0-1, or raw weighted sum)
        max_possible: Maximum possible score. If 1.0 (default), assumes weighted is already normalized.
                     If > 1, assumes weighted is raw sum and normalizes by this value.

    Returns:
        Normalized score between 0 and 1
    """
    if max_possible == 0:
        return 0.0
    if max_possible == 1.0:
        # Already normalized [0,1], just bound
        return min(weighted, 1.0)
    # Raw weighted sum, normalize by max possible
    return min(weighted / max_possible, 1.0)