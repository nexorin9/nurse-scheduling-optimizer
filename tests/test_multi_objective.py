"""Tests for multi-objective optimization."""
import pytest

from src.models.objective import (
    ObjectiveWeight,
    ObjectiveWeightConfig,
    ObjectiveScore,
    compute_weighted_score,
    normalize_weighted_score,
)


class TestObjectiveWeight:
    """Tests for ObjectiveWeight dataclass."""

    def test_default_weights(self):
        """Test default weights have expected values."""
        weights = ObjectiveWeight()
        assert weights.coverage == 10.0
        assert weights.fairness == 8.0
        assert weights.preferences == 6.0

    def test_custom_weights(self):
        """Test custom weights."""
        weights = ObjectiveWeight(coverage=5.0, fairness=7.0, preferences=3.0)
        assert weights.coverage == 5.0
        assert weights.fairness == 7.0
        assert weights.preferences == 3.0


class TestObjectiveWeightConfig:
    """Tests for ObjectiveWeightConfig Pydantic model."""

    def test_default_config(self):
        """Test default configuration."""
        config = ObjectiveWeightConfig()
        assert config.coverage == 10.0
        assert config.fairness == 8.0
        assert config.preferences == 6.0

    def test_custom_config(self):
        """Test custom configuration."""
        config = ObjectiveWeightConfig(coverage=5.0, fairness=7.0, preferences=3.0)
        assert config.coverage == 5.0
        assert config.fairness == 7.0
        assert config.preferences == 3.0

    def test_config_validation(self):
        """Test weight validation (0-10 range)."""
        # Valid weights should work
        config = ObjectiveWeightConfig(coverage=0.0, fairness=10.0)
        assert config.coverage == 0.0
        assert config.fairness == 10.0

        # Invalid weights should raise validation error
        with pytest.raises(Exception):  # pydantic validation error
            ObjectiveWeightConfig(coverage=-1.0)

        with pytest.raises(Exception):
            ObjectiveWeightConfig(coverage=11.0)


class TestObjectiveScore:
    """Tests for ObjectiveScore dataclass."""

    def test_default_scores(self):
        """Test default scores."""
        scores = ObjectiveScore()
        assert scores.coverage_rate == 0.0
        assert scores.fairness_score == 0.0
        assert scores.preference_rate == 0.0
        assert scores.overall_score == 0.0

    def test_custom_scores(self):
        """Test custom scores."""
        scores = ObjectiveScore(coverage_rate=0.8, fairness_score=0.9, preference_rate=0.7)
        assert scores.coverage_rate == 0.8
        assert scores.fairness_score == 0.9
        assert scores.preference_rate == 0.7


class TestComputeWeightedScore:
    """Tests for weighted score computation."""

    def test_balanced_weights(self):
        """Test with balanced weights (all equal)."""
        weights = ObjectiveWeight(coverage=1.0, fairness=1.0, preferences=1.0)
        scores = ObjectiveScore(coverage_rate=0.5, fairness_score=0.5, preference_rate=0.5)
        result = compute_weighted_score(weights, scores)
        assert result == 0.5

    def test_weighted_toward_coverage(self):
        """Test when coverage has highest weight."""
        weights = ObjectiveWeight(coverage=10.0, fairness=1.0, preferences=1.0)
        scores = ObjectiveScore(coverage_rate=1.0, fairness_score=0.0, preference_rate=0.0)
        result = compute_weighted_score(weights, scores)
        # (10*1 + 1*0 + 1*0) / 12 = 10/12 ≈ 0.833
        assert abs(result - 10.0 / 12.0) < 0.01

    def test_zero_weights(self):
        """Test with all zero weights."""
        weights = ObjectiveWeight(coverage=0.0, fairness=0.0, preferences=0.0)
        scores = ObjectiveScore(coverage_rate=1.0, fairness_score=1.0, preference_rate=1.0)
        result = compute_weighted_score(weights, scores)
        assert result == 0.0

    def test_partial_satisfaction(self):
        """Test with partial satisfaction scores."""
        weights = ObjectiveWeight(coverage=10.0, fairness=8.0, preferences=6.0)
        scores = ObjectiveScore(coverage_rate=0.8, fairness_score=0.9, preference_rate=0.5)
        result = compute_weighted_score(weights, scores)
        # (10*0.8 + 8*0.9 + 6*0.5) / 24 = (8 + 7.2 + 3) / 24 = 18.2 / 24 ≈ 0.758
        expected = (10 * 0.8 + 8 * 0.9 + 6 * 0.5) / 24
        assert abs(result - expected) < 0.01


class TestNormalizeWeightedScore:
    """Tests for score normalization."""

    def test_normalize_mid_value(self):
        """Test normalizing a mid-range value."""
        result = normalize_weighted_score(15.0, max_possible=30.0)
        assert result == 0.5

    def test_normalize_max_value(self):
        """Test normalizing maximum value."""
        result = normalize_weighted_score(30.0, max_possible=30.0)
        assert result == 1.0

    def test_normalize_zero_max(self):
        """Test normalizing when max is zero."""
        result = normalize_weighted_score(10.0, max_possible=0.0)
        assert result == 0.0

    def test_normalize_above_max(self):
        """Test normalizing value above max (should cap at 1.0)."""
        result = normalize_weighted_score(40.0, max_possible=30.0)
        assert result == 1.0


class TestMultiObjectiveIntegration:
    """Integration tests for multi-objective optimization."""

    def test_weight_config_to_weight(self):
        """Test converting config to weights."""
        config = ObjectiveWeightConfig(coverage=5.0, fairness=7.0, preferences=3.0)
        weights = ObjectiveWeight(
            coverage=config.coverage,
            fairness=config.fairness,
            preferences=config.preferences,
        )
        assert weights.coverage == 5.0
        assert weights.fairness == 7.0
        assert weights.preferences == 3.0

    def test_full_objective_pipeline(self):
        """Test the full pipeline: weights + scores -> weighted -> normalized."""
        # Configuration
        weights = ObjectiveWeight(coverage=10.0, fairness=8.0, preferences=6.0)

        # Scores after solving
        scores = ObjectiveScore(coverage_rate=0.85, fairness_score=0.75, preference_rate=0.60)

        # Compute weighted score (already returns normalized 0-1 value)
        weighted = compute_weighted_score(weights, scores)

        # Since compute_weighted_score already returns normalized 0-1,
        # we use max_possible=1.0 (identity normalization)
        normalized = normalize_weighted_score(weighted, max_possible=1.0)

        assert 0.0 <= normalized <= 1.0
        # Expected: (10*0.85 + 8*0.75 + 6*0.60) / 24 = 17.5 / 24 ≈ 0.729
        expected = (10 * 0.85 + 8 * 0.75 + 6 * 0.60) / 24
        assert abs(normalized - expected) < 0.01