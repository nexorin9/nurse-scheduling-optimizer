"""HTML Calendar Exporter for schedule results."""
from pathlib import Path
from typing import Optional

from src.models import ScheduleResult, Nurse, Shift


class HTMLCalendarExporter:
    """Generate HTML calendar view of schedule."""

    def __init__(self):
        self._css_styles = """
        <style>
            * { box-sizing: border-box; }
            body { font-family: 'Microsoft YaHei', Arial, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }
            .container { max-width: 1200px; margin: 0 auto; background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
            h1 { color: #2c3e50; border-bottom: 2px solid #3498db; padding-bottom: 10px; }
            h2 { color: #34495e; margin-top: 30px; }
            .summary { display: flex; gap: 20px; margin: 20px 0; flex-wrap: wrap; }
            .summary-card { background: #3498db; color: white; padding: 15px 20px; border-radius: 6px; min-width: 120px; }
            .summary-card.warning { background: #e74c3c; }
            .summary-card.success { background: #27ae60; }
            .summary-card h3 { margin: 0 0 5px 0; font-size: 14px; opacity: 0.9; }
            .summary-card p { margin: 0; font-size: 24px; font-weight: bold; }
            table { width: 100%; border-collapse: collapse; margin: 20px 0; }
            th, td { border: 1px solid #ddd; padding: 10px; text-align: center; }
            th { background: #3498db; color: white; font-weight: normal; }
            tr:nth-child(even) { background: #f9f9f9; }
            tr:hover { background: #ebf5fb; }
            .nurse-badge { display: inline-block; padding: 4px 8px; border-radius: 4px; font-size: 12px; background: #e3f2fd; color: #2980b9; margin: 2px; }
            .nurse-badge.night { background: #e8f4fd; color: #1a5276; }
            .nurse-badge.oncall { background: #fef9e7; color: #9a7d0a; }
            .legend { display: flex; gap: 15px; margin: 15px 0; flex-wrap: wrap; }
            .legend-item { display: flex; align-items: center; gap: 5px; }
            .legend-color { width: 16px; height: 16px; border-radius: 3px; }
            .filter-section { margin: 20px 0; padding: 15px; background: #f8f9fa; border-radius: 6px; }
            .filter-section label { margin-right: 10px; font-weight: bold; }
            .filter-section select, .filter-section input { padding: 6px 10px; border: 1px solid #ddd; border-radius: 4px; }
            .calendar-nav { display: flex; justify-content: space-between; align-items: center; margin: 15px 0; }
            .calendar-nav button { padding: 8px 15px; background: #3498db; color: white; border: none; border-radius: 4px; cursor: pointer; }
            .calendar-nav button:hover { background: #2980b9; }
            .stats-table th { background: #2c3e50; }
            @media print { body { background: white; } .container { box-shadow: none; } }
        </style>
        """

    def export(
        self,
        results: list[ScheduleResult],
        output_path: Path | str,
        nurses: Optional[list[Nurse]] = None,
        shifts: Optional[list[Shift]] = None,
        title: str = "护士排班表",
    ) -> Path:
        """
        Export schedule results to HTML calendar view.

        Args:
            results: List of schedule assignments
            output_path: Output file path
            nurses: Optional nurse list for name lookup
            shifts: Optional shift list for name lookup
            title: Page title

        Returns:
            Path to the exported HTML file
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        nurse_map = {n.id: n for n in nurses} if nurses else {}
        shift_map = {s.id: s for s in shifts} if shifts else {}

        # Get unique dates and shifts
        dates = sorted(set(r.date for r in results))
        shift_ids = sorted(set(r.shift_id for r in results))

        # Build calendar data
        calendar_data: dict[str, dict[str, list[str]]] = {}
        for date in dates:
            calendar_data[date] = {shift: [] for shift in shift_ids}

        for r in results:
            if r.date in calendar_data and r.shift_id in calendar_data[r.date]:
                calendar_data[r.date][r.shift_id].append(r.nurse_id)

        # Generate HTML
        html = self._generate_html(
            calendar_data=calendar_data,
            dates=dates,
            shift_ids=shift_ids,
            shift_map=shift_map,
            nurse_map=nurse_map,
            results=results,
            title=title,
        )

        output_path.write_text(html, encoding="utf-8")
        return output_path

    def _generate_html(
        self,
        calendar_data: dict[str, dict[str, list[str]]],
        dates: list[str],
        shift_ids: list[str],
        shift_map: dict[str, Shift],
        nurse_map: dict[str, Nurse],
        results: list[ScheduleResult],
        title: str,
    ) -> str:
        """Generate complete HTML document."""
        # Calculate stats
        total_assignments = len(results)
        covered = sum(1 for r in results if r.covered)
        uncovered = total_assignments - covered
        unique_nurses = len(set(r.nurse_id for r in results))

        # Build shift table header
        shift_header_cells = "".join(
            f'<th>{shift_map.get(sid, sid).name if sid in shift_map else sid}</th>'
            for sid in shift_ids
        )

        # Build calendar rows
        calendar_rows = ""
        for date in dates:
            cells = f'<td style="background: #f0f0f0; font-weight: bold;">{date}</td>'
            for shift_id in shift_ids:
                nurse_ids = calendar_data.get(date, {}).get(shift_id, [])
                if nurse_ids:
                    badges = "".join(
                        f'<span class="nurse-badge">{nid}</span>'
                        for nid in nurse_ids
                    )
                    cells += f'<td>{badges}</td>'
                else:
                    cells += '<td style="color: #ccc;">-</td>'
            calendar_rows += f"<tr>{cells}</tr>"

        # Build nurse legend
        legend_items = ""
        for nid, nurse in nurse_map.items():
            legend_items += f'<div class="legend-item"><span class="legend-color" style="background: #{hash(nid) % 0xFFFFFF:06x}"></span>{nurse.name}</div>'

        html_template = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>{title}</title>
    {self._css_styles}
</head>
<body>
    <div class="container">
        <h1>🏥 {title}</h1>

        <div class="summary">
            <div class="summary-card">
                <h3>总班次</h3>
                <p>{total_assignments}</p>
            </div>
            <div class="summary-card success">
                <h3>已覆盖</h3>
                <p>{covered}</p>
            </div>
            <div class="summary-card warning" style="display: {'none' if uncovered == 0 else 'block'}">
                <h3>未覆盖</h3>
                <p>{uncovered}</p>
            </div>
            <div class="summary-card">
                <h3>涉及护士</h3>
                <p>{unique_nurses}</p>
            </div>
        </div>

        <h2>📅 日历视图</h2>
        <table class="calendar">
            <thead>
                <tr>
                    <th>日期</th>
                    {shift_header_cells}
                </tr>
            </thead>
            <tbody>
                {calendar_rows}
            </tbody>
        </table>

        <h2>📊 统计信息</h2>
        <table class="stats-table">
            <thead>
                <tr>
                    <th>护士</th>
                    <th>值班次数</th>
                </tr>
            </thead>
            <tbody>
                {self._generate_stats_rows(results, nurse_map)}
            </tbody>
        </table>

        <h2>图例</h2>
        <div class="legend">
            {legend_items}
        </div>
    </div>
</body>
</html>"""

        return html_template

    def _generate_stats_rows(
        self,
        results: list[ScheduleResult],
        nurse_map: dict[str, Nurse],
    ) -> str:
        """Generate statistics table rows."""
        nurse_counts: dict[str, int] = {}
        for r in results:
            nurse_counts[r.nurse_id] = nurse_counts.get(r.nurse_id, 0) + 1

        rows = ""
        for nurse_id, count in sorted(nurse_counts.items(), key=lambda x: -x[1]):
            nurse = nurse_map.get(nurse_id)
            name = nurse.name if nurse else nurse_id
            rows += f"<tr><td>{name}</td><td>{count}</td></tr>"

        return rows if rows else "<tr><td colspan='2'>无数据</td></tr>"