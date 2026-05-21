"""Tests for reports module."""
import tempfile
from pathlib import Path

import pytest

from src.models import ScheduleResult, Nurse, Shift
from src.models.shift import ShiftType
from src.reports.cli_reporter import CLIReporter
from src.reports.csv_exporter import CSVExporter
from src.reports.html_calendar import HTMLCalendarExporter
from src.reports.schedule_visualizer import ScheduleVisualizer


@pytest.fixture
def sample_nurses():
    return [
        Nurse(id="N001", name="张三", department="内科", skills=["急诊"], preferences=[], max_shifts_per_week=5),
        Nurse(id="N002", name="李四", department="内科", skills=["心内"], preferences=[], max_shifts_per_week=5),
        Nurse(id="N003", name="王五", department="外科", skills=["外科"], preferences=[], max_shifts_per_week=5),
    ]


@pytest.fixture
def sample_shifts():
    return [
        Shift(id="D", name="白班", shift_type=ShiftType.DAY, start_time="08:00", end_time="16:00", required_count=2),
        Shift(id="N", name="夜班", shift_type=ShiftType.NIGHT, start_time="20:00", end_time="08:00", required_count=1),
        Shift(id="O", name="值班", shift_type=ShiftType.ON_CALL, start_time="08:00", end_time="20:00", required_count=1),
    ]


@pytest.fixture
def sample_results():
    return [
        ScheduleResult(date="2024-01-01", shift_id="D", nurse_id="N001", covered=True),
        ScheduleResult(date="2024-01-01", shift_id="D", nurse_id="N002", covered=True),
        ScheduleResult(date="2024-01-01", shift_id="N", nurse_id="N003", covered=True),
        ScheduleResult(date="2024-01-02", shift_id="D", nurse_id="N001", covered=True),
        ScheduleResult(date="2024-01-02", shift_id="D", nurse_id="N003", covered=True),
        ScheduleResult(date="2024-01-02", shift_id="N", nurse_id="N002", covered=True),
    ]


class TestCLIReporter:
    """Tests for CLI reporter."""

    def test_print_summary(self, sample_results, sample_nurses, sample_shifts):
        """Test summary printing."""
        reporter = CLIReporter()
        # Should not raise
        reporter.print_summary(sample_results, sample_nurses, sample_shifts)

    def test_print_shift_coverage(self, sample_results, sample_shifts):
        """Test shift coverage report."""
        reporter = CLIReporter()
        reporter.print_shift_coverage(sample_results, sample_shifts)

    def test_print_nurse_workload(self, sample_results, sample_nurses):
        """Test nurse workload report."""
        reporter = CLIReporter()
        reporter.print_nurse_workload(sample_results, sample_nurses)

    def test_print_uncovered_shifts(self, sample_results, sample_shifts):
        """Test uncovered shifts report."""
        reporter = CLIReporter()
        reporter.print_uncovered_shifts(sample_results, sample_shifts)

    def test_print_conflicts(self):
        """Test conflict report."""
        reporter = CLIReporter()
        conflicts = [
            {"type": "double_booking", "description": "护士 N001 在 2024-01-01 有多个班次", "severity": "error"},
        ]
        reporter.print_conflicts(conflicts)


class TestCSVExporter:
    """Tests for CSV exporter."""

    def test_export_basic(self, sample_results, sample_nurses, sample_shifts):
        """Test basic CSV export."""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "schedule.csv"
            exporter = CSVExporter()
            result = exporter.export(sample_results, output_path, sample_nurses, sample_shifts)

            assert result.exists()
            content = result.read_text(encoding="utf-8")
            assert "date,shift_id,shift_name,nurse_id,nurse_name,covered" in content
            assert "张三" in content

    def test_export_matrix(self, sample_results):
        """Test matrix export."""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "matrix.csv"
            exporter = CSVExporter()
            days = ["2024-01-01", "2024-01-02"]
            shifts = ["D", "N"]
            nurses = ["N001", "N002", "N003"]

            result = exporter.export_matrix(sample_results, output_path, days, shifts, nurses)

            assert result.exists()
            content = result.read_text(encoding="utf-8")
            assert "日期" in content
            assert "D" in content

    def test_export_summary(self, sample_results, sample_nurses):
        """Test summary export."""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "summary.csv"
            exporter = CSVExporter()
            result = exporter.export_summary(sample_results, output_path, sample_nurses)

            assert result.exists()
            content = result.read_text(encoding="utf-8")
            assert "nurse_id" in content
            assert "张三" in content


class TestHTMLCalendarExporter:
    """Tests for HTML calendar exporter."""

    def test_export_html(self, sample_results, sample_nurses, sample_shifts):
        """Test HTML calendar export."""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "calendar.html"
            exporter = HTMLCalendarExporter()
            result = exporter.export(sample_results, output_path, sample_nurses, sample_shifts)

            assert result.exists()
            content = result.read_text(encoding="utf-8")
            assert "<!DOCTYPE html>" in content
            assert "护士排班表" in content
            assert "张三" in content

    def test_export_custom_title(self, sample_results):
        """Test HTML export with custom title."""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "calendar.html"
            exporter = HTMLCalendarExporter()
            result = exporter.export(sample_results, output_path, title="自定义标题")

            assert result.exists()
            content = result.read_text(encoding="utf-8")
            assert "自定义标题" in content


class TestScheduleVisualizer:
    """Tests for schedule visualizer."""

    def test_detect_conflicts(self, sample_results, sample_nurses, sample_shifts):
        """Test conflict detection."""
        visualizer = ScheduleVisualizer()
        constraints = []
        conflicts = visualizer.detect_conflicts(
            sample_results, sample_nurses, sample_shifts, constraints
        )
        assert isinstance(conflicts, list)

    def test_detect_double_booking(self, sample_nurses, sample_shifts):
        """Test double booking detection."""
        # Create results with same nurse booked twice on same day
        results = [
            ScheduleResult(date="2024-01-01", shift_id="D", nurse_id="N001", covered=True),
            ScheduleResult(date="2024-01-01", shift_id="N", nurse_id="N001", covered=True),
        ]
        visualizer = ScheduleVisualizer()
        conflicts = visualizer.detect_conflicts(results, sample_nurses, sample_shifts, [])

        double_booking = [c for c in conflicts if c.get("type") == "double_booking"]
        assert len(double_booking) > 0

    def test_detect_insufficient_coverage(self, sample_nurses, sample_shifts):
        """Test insufficient coverage detection."""
        # Only 1 nurse for a shift that requires 2
        results = [
            ScheduleResult(date="2024-01-01", shift_id="D", nurse_id="N001", covered=True),
            # Missing one nurse for D shift which requires 2
        ]
        visualizer = ScheduleVisualizer()
        conflicts = visualizer.detect_conflicts(results, sample_nurses, sample_shifts, [])

        coverage = [c for c in conflicts if c.get("type") == "insufficient_coverage"]
        assert len(coverage) > 0

    def test_conflict_summary(self):
        """Test conflict summary generation."""
        visualizer = ScheduleVisualizer()
        conflicts = [
            {"type": "double_booking", "description": "test1", "severity": "error"},
            {"type": "double_booking", "description": "test2", "severity": "error"},
            {"type": "uncovered", "description": "test3", "severity": "warning"},
        ]
        summary = visualizer.generate_conflict_summary(conflicts)

        assert summary["double_booking"] == 2
        assert summary["uncovered"] == 1

    def test_visualize_timeline(self, sample_results, sample_nurses, sample_shifts):
        """Test timeline visualization."""
        visualizer = ScheduleVisualizer()
        # Should not raise
        visualizer.visualize_schedule_timeline(sample_results, sample_nurses, sample_shifts)