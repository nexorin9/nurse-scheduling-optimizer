"""Tests for solve history management."""
from datetime import datetime, timedelta

import pytest

from src.models.solve_record import SolveRecord, SolveStatsRecord, HistoryCompareResult
from src.history.manager import HistoryManager


class TestSolveStatsRecord:
    """Tests for SolveStatsRecord model."""

    def test_create_stats_record(self):
        """Test creating a stats record."""
        stats = SolveStatsRecord(
            solve_time_seconds=1.5,
            num_variables=100,
            num_constraints=200,
            status="optimal",
            num_solutions=3,
            fairness_score=0.85,
            night_shift_distribution={"nurse1": 2, "nurse2": 1},
        )
        assert stats.solve_time_seconds == 1.5
        assert stats.status == "optimal"
        assert stats.night_shift_distribution["nurse1"] == 2


class TestSolveRecord:
    """Tests for SolveRecord model."""

    def test_create_record(self):
        """Test creating a solve record."""
        stats = SolveStatsRecord(
            solve_time_seconds=2.0,
            num_variables=100,
            num_constraints=200,
            status="optimal",
            num_solutions=5,
        )
        record = SolveRecord.create(
            config_path="data/sample_config.yaml",
            stats=stats,
            duration_days=7,
            num_nurses=10,
            num_shifts=3,
        )
        assert record.config_path == "data/sample_config.yaml"
        assert record.result_count == 5
        assert record.duration_days == 7

    def test_record_timestamp(self):
        """Test that record has a timestamp."""
        stats = SolveStatsRecord()
        record = SolveRecord.create(
            config_path="test.yaml",
            stats=stats,
            duration_days=1,
            num_nurses=1,
            num_shifts=1,
        )
        assert record.timestamp is not None
        # Should be parseable as ISO format
        datetime.fromisoformat(record.timestamp)


class TestHistoryManager:
    """Tests for HistoryManager."""

    def test_save_and_load_record(self, tmp_path):
        """Test saving and loading a record."""
        manager = HistoryManager(tmp_path)

        stats = SolveStatsRecord(
            solve_time_seconds=1.0,
            num_variables=50,
            num_constraints=100,
            status="optimal",
        )
        record = SolveRecord.create(
            config_path="test.yaml",
            stats=stats,
            duration_days=7,
            num_nurses=5,
            num_shifts=3,
        )

        filepath = manager.save_record(record)
        assert filepath.exists()

        loaded = manager.load_record(filepath)
        assert loaded.config_path == "test.yaml"
        assert loaded.stats.status == "optimal"

    def test_load_history_empty(self, tmp_path):
        """Test loading history from empty directory."""
        manager = HistoryManager(tmp_path)
        history = manager.load_history()
        assert history == []

    def test_load_history_order(self, tmp_path):
        """Test that history is sorted by timestamp (newest first)."""
        manager = HistoryManager(tmp_path)

        base_time = datetime.now()
        for i in range(3):
            stats = SolveStatsRecord(solve_time_seconds=float(i))
            record = SolveRecord.create(
                config_path=f"config_{i}.yaml",
                stats=stats,
                duration_days=7,
                num_nurses=5,
                num_shifts=3,
            )
            # Use distinct timestamps to ensure ordering
            record.timestamp = (base_time + timedelta(seconds=i)).isoformat()
            manager.save_record(record)

        history = manager.load_history()
        # Should have 3 records
        assert len(history) == 3
        # Newest first means config_2.yaml should be first
        assert history[0].config_path == "config_2.yaml"
        assert history[2].config_path == "config_0.yaml"

    def test_get_latest(self, tmp_path):
        """Test getting the latest record."""
        manager = HistoryManager(tmp_path)

        # Initially none
        assert manager.get_latest() is None

        stats = SolveStatsRecord()
        record = SolveRecord.create(
            config_path="first.yaml",
            stats=stats,
            duration_days=7,
            num_nurses=5,
            num_shifts=3,
        )
        manager.save_record(record)

        latest = manager.get_latest()
        assert latest is not None
        assert latest.config_path == "first.yaml"

    def test_compare_records(self, tmp_path):
        """Test comparing two records."""
        manager = HistoryManager(tmp_path)

        stats_a = SolveStatsRecord(
            solve_time_seconds=1.0,
            status="optimal",
            num_solutions=5,
            fairness_score=0.7,
        )
        record_a = SolveRecord.create(
            config_path="a.yaml",
            stats=stats_a,
            duration_days=7,
            num_nurses=5,
            num_shifts=3,
        )
        record_a.timestamp = (datetime.now() - timedelta(hours=1)).isoformat()

        stats_b = SolveStatsRecord(
            solve_time_seconds=2.0,
            status="feasible",
            num_solutions=10,
            fairness_score=0.85,
        )
        record_b = SolveRecord.create(
            config_path="b.yaml",
            stats=stats_b,
            duration_days=7,
            num_nurses=5,
            num_shifts=3,
        )
        record_b.timestamp = datetime.now().isoformat()

        comparison = manager.compare(record_a, record_b)

        assert comparison.solution_count_diff == 5
        assert comparison.status_a == "optimal"
        assert comparison.status_b == "feasible"
        assert comparison.fairness_score_diff == pytest.approx(0.15)


class TestHistoryCompareResult:
    """Tests for HistoryCompareResult."""

    def test_compare_result_model(self):
        """Test HistoryCompareResult model validation."""
        stats = SolveStatsRecord()
        record = SolveRecord.create(
            config_path="test.yaml",
            stats=stats,
            duration_days=7,
            num_nurses=5,
            num_shifts=3,
        )

        comparison = HistoryCompareResult(
            record_a=record,
            record_b=record,
            time_diff=3600.0,
            solution_count_diff=2,
            status_a="optimal",
            status_b="feasible",
            fairness_score_diff=0.1,
            coverage_a=5,
            coverage_b=7,
            coverage_diff=2,
        )

        assert comparison.time_diff == 3600.0
        assert comparison.coverage_diff == 2