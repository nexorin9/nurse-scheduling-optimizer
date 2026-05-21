"""Tests for web exporter and schedule viewer."""

import pytest

from src.models import Nurse, Shift, ScheduleResult
from src.reports.web_exporter import WebExporter, export_schedule_web


class TestWebExporter:
    """Test WebExporter functionality."""

    @pytest.fixture
    def sample_data(self):
        """Create sample data for testing."""
        nurses = [
            Nurse(id="N1", name="张三", department="内科", skills=["急诊"]),
            Nurse(id="N2", name="李四", department="外科", skills=["手术"]),
            Nurse(id="N3", name="王五", department="内科", skills=["ICU"]),
        ]
        shifts = [
            Shift(id="D", name="白班", start_time="08:00", end_time="18:00", required_count=2, shift_type="day"),
            Shift(id="N", name="夜班", start_time="18:00", end_time="08:00", required_count=1, shift_type="night"),
        ]
        results = [
            ScheduleResult(date="2024-01-01", shift_id="D", nurse_id="N1", covered=True),
            ScheduleResult(date="2024-01-01", shift_id="D", nurse_id="N2", covered=True),
            ScheduleResult(date="2024-01-01", shift_id="N", nurse_id="N3", covered=True),
            ScheduleResult(date="2024-01-02", shift_id="D", nurse_id="N1", covered=True),
        ]
        return nurses, shifts, results

    def test_web_exporter_init(self):
        """Test WebExporter initialization."""
        exporter = WebExporter()
        assert exporter is not None
        assert hasattr(exporter, '_html_template')

    def test_export_simple(self, tmp_path, sample_data):
        """Test simple export."""
        nurses, shifts, results = sample_data
        output_path = tmp_path / "schedule.html"

        exporter = WebExporter()
        result_path = exporter.export(results, output_path, nurses, shifts, title="测试排班表")

        assert result_path.exists()
        content = result_path.read_text(encoding="utf-8")
        assert "测试排班表" in content
        assert "张三" in content
        assert "李四" in content

    def test_export_contains_calendar(self, tmp_path, sample_data):
        """Test that exported HTML contains calendar data."""
        nurses, shifts, results = sample_data
        output_path = tmp_path / "schedule.html"

        exporter = WebExporter()
        exporter.export(results, output_path, nurses, shifts)

        content = output_path.read_text(encoding="utf-8")
        assert "2024-01-01" in content
        assert "2024-01-02" in content
        assert "白班" in content
        assert "夜班" in content

    def test_export_contains_nurse_colors(self, tmp_path, sample_data):
        """Test that nurse badges have colors."""
        nurses, shifts, results = sample_data
        output_path = tmp_path / "schedule.html"

        exporter = WebExporter()
        exporter.export(results, output_path, nurses, shifts)

        content = output_path.read_text(encoding="utf-8")
        assert "nurse-badge" in content
        assert "background:" in content

    def test_export_no_nurses(self, tmp_path):
        """Test export without nurse information."""
        results = [
            ScheduleResult(date="2024-01-01", shift_id="D", nurse_id="N1", covered=True),
        ]
        output_path = tmp_path / "schedule.html"

        exporter = WebExporter()
        result_path = exporter.export(results, output_path, title="简单排班表")

        assert result_path.exists()
        content = result_path.read_text(encoding="utf-8")
        assert "简单排班表" in content

    def test_export_empty_results(self, tmp_path, sample_data):
        """Test export with empty results."""
        nurses, shifts, _ = sample_data
        output_path = tmp_path / "schedule.html"

        exporter = WebExporter()
        result_path = exporter.export([], output_path, nurses, shifts)

        assert result_path.exists()
        content = result_path.read_text(encoding="utf-8")
        assert "0" in content  # Zero total assignments


class TestExportScheduleWeb:
    """Test convenience function."""

    def test_export_schedule_web_function(self, tmp_path):
        """Test export_schedule_web convenience function."""
        results = [
            ScheduleResult(date="2024-01-01", shift_id="D", nurse_id="N1", covered=True),
        ]
        nurses = [Nurse(id="N1", name="测试护士", department="测试科", skills=[])]

        output_path = tmp_path / "test.html"
        result = export_schedule_web(results, output_path, nurses=nurses, title="测试")

        assert result.exists()
        assert "测试" in result.read_text(encoding="utf-8")


class TestScheduleViewerInteraction:
    """Test schedule viewer interactions."""

    def test_modal_functionality(self, tmp_path):
        """Test modal show/hide in exported HTML."""
        results = [
            ScheduleResult(date="2024-01-01", shift_id="D", nurse_id="N1", covered=True),
        ]
        nurses = [Nurse(id="N1", name="测试", department="科", skills=[])]
        shifts = [Shift(id="D", name="白班", start_time="08:00", end_time="18:00", required_count=1)]

        exporter = WebExporter()
        output_path = tmp_path / "viewer.html"
        exporter.export(results, output_path, nurses, shifts)

        content = output_path.read_text(encoding="utf-8")
        assert "modal" in content
        assert "showDetail" in content
        assert "closeModal" in content

    def test_filter_section_exists(self, tmp_path):
        """Test that filter controls are present."""
        results = [
            ScheduleResult(date="2024-01-01", shift_id="D", nurse_id="N1", covered=True),
        ]

        exporter = WebExporter()
        output_path = tmp_path / "viewer.html"
        exporter.export(results, output_path, title="筛选测试")

        content = output_path.read_text(encoding="utf-8")
        assert 'id="deptFilter"' in content
        assert 'id="nurseFilter"' in content
        assert 'applyFilters()' in content

    def test_export_button_exists(self, tmp_path):
        """Test export functionality in exported HTML."""
        results = [
            ScheduleResult(date="2024-01-01", shift_id="D", nurse_id="N1", covered=True),
        ]

        exporter = WebExporter()
        output_path = tmp_path / "viewer.html"
        exporter.export(results, output_path)

        content = output_path.read_text(encoding="utf-8")
        assert "exportCSV()" in content
        assert "window.print()" in content