"""Web Exporter for generating interactive HTML schedule viewer."""
from pathlib import Path
from typing import Optional

from src.models import ScheduleResult, Nurse, Shift, Department


class WebExporter:
    """Generate interactive web viewer for schedule results."""

    def __init__(self):
        self._html_template = self._get_html_template()

    def export(
        self,
        results: list[ScheduleResult],
        output_path: Path | str,
        nurses: Optional[list[Nurse]] = None,
        shifts: Optional[list[Shift]] = None,
        departments: Optional[list[Department]] = None,
        title: str = "护士排班表",
    ) -> Path:
        """
        Export schedule results to interactive HTML viewer.

        Args:
            results: List of schedule assignments
            output_path: Output file path
            nurses: Optional nurse list for name lookup
            shifts: Optional shift list for name lookup
            departments: Optional department list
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
        nurse_ids = sorted(set(r.nurse_id for r in results))

        # Build calendar data
        calendar_data: dict[str, dict[str, list[str]]] = {}
        for date in dates:
            calendar_data[date] = {shift: [] for shift in shift_ids}

        for r in results:
            if r.date in calendar_data and r.shift_id in calendar_data[r.date]:
                calendar_data[r.date][r.shift_id].append(r.nurse_id)

        # Generate HTML with embedded data
        html = self._html_template.format(
            title=title,
            dates_json=self._escape_json(dates),
            shifts_json=self._escape_json(shift_ids),
            nurse_ids_json=self._escape_json(nurse_ids),
            calendar_data_json=self._escape_json(self._build_calendar_data(calendar_data)),
            nurse_map_json=self._escape_json({nid: nurse_map[nid].name for nid in nurse_ids if nid in nurse_map}),
            shift_map_json=self._escape_json({sid: shift_map[sid].name for sid in shift_ids if sid in shift_map}),
            total_assignments=len(results),
            unique_nurses=len(nurse_ids),
        )

        output_path.write_text(html, encoding="utf-8")
        return output_path

    def _build_calendar_data(self, calendar_data: dict[str, dict[str, list[str]]]) -> dict:
        """Build calendar data structure for JSON serialization."""
        result = {}
        for date, shifts in calendar_data.items():
            result[date] = {}
            for shift_id, nurse_ids in shifts.items():
                result[date][shift_id] = nurse_ids
        return result

    def _escape_json(self, obj) -> str:
        """Convert object to JSON string."""
        import json
        return json.dumps(obj, ensure_ascii=False)

    def _get_html_template(self) -> str:
        """Return the HTML template with embedded JavaScript."""
        return """<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>{title}</title>
    <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{ font-family: 'Microsoft YaHei', Arial, sans-serif; background: #f5f5f5; padding: 20px; }}
        .container {{ max-width: 1400px; margin: 0 auto; background: white; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1); padding: 20px; }}
        h1 {{ color: #2c3e50; border-bottom: 2px solid #3498db; padding-bottom: 10px; margin-bottom: 20px; }}
        .summary {{ display: flex; gap: 15px; margin-bottom: 20px; flex-wrap: wrap; }}
        .summary-card {{ background: #3498db; color: white; padding: 12px 20px; border-radius: 6px; min-width: 100px; }}
        .summary-card h3 {{ font-size: 12px; opacity: 0.9; margin-bottom: 5px; }}
        .summary-card p {{ font-size: 20px; font-weight: bold; }}
        .filter-section {{ background: #f8f9fa; padding: 15px; border-radius: 6px; margin-bottom: 20px; }}
        .filter-section label {{ margin-right: 15px; font-weight: bold; }}
        .filter-section select, .filter-section input {{ padding: 6px 10px; border: 1px solid #ddd; border-radius: 4px; margin-right: 10px; }}
        .calendar-container {{ overflow-x: auto; }}
        table {{ width: 100%; border-collapse: collapse; }}
        th, td {{ border: 1px solid #ddd; padding: 8px; text-align: center; }}
        th {{ background: #3498db; color: white; position: sticky; top: 0; }}
        tr:nth-child(even) {{ background: #f9f9f9; }}
        tr:hover {{ background: #ebf5fb; }}
        .nurse-cell {{ display: flex; flex-wrap: wrap; gap: 4px; justify-content: center; }}
        .nurse-badge {{ display: inline-block; padding: 3px 8px; border-radius: 4px; font-size: 11px; cursor: pointer; }}
        .date-cell {{ background: #f0f0f0; font-weight: bold; white-space: nowrap; }}
        .modal {{ display: none; position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); z-index: 1000; }}
        .modal-content {{ background: white; max-width: 400px; margin: 100px auto; padding: 20px; border-radius: 8px; }}
        .modal h3 {{ margin-bottom: 15px; color: #2c3e50; }}
        .modal p {{ margin-bottom: 10px; }}
        .modal-close {{ background: #3498db; color: white; border: none; padding: 8px 20px; border-radius: 4px; cursor: pointer; margin-top: 10px; }}
        .legend {{ display: flex; flex-wrap: wrap; gap: 10px; margin-top: 15px; padding: 10px; background: #f8f9fa; border-radius: 4px; }}
        .legend-item {{ display: flex; align-items: center; gap: 5px; font-size: 12px; }}
        .legend-color {{ width: 14px; height: 14px; border-radius: 3px; }}
        .btn {{ padding: 8px 15px; background: #3498db; color: white; border: none; border-radius: 4px; cursor: pointer; }}
        .btn:hover {{ background: #2980b9; }}
        @media print {{ body {{ background: white; }} .filter-section, .btn {{ display: none; }} }}
    </style>
</head>
<body>
    <div class="container">
        <h1>🏥 {title}</h1>

        <div class="summary">
            <div class="summary-card">
                <h3>总班次</h3>
                <p>{total_assignments}</p>
            </div>
            <div class="summary-card">
                <h3>涉及护士</h3>
                <p>{unique_nurses}</p>
            </div>
        </div>

        <div class="filter-section">
            <label>筛选：</label>
            <select id="deptFilter">
                <option value="">全部科室</option>
            </select>
            <select id="nurseFilter">
                <option value="">全部护士</option>
            </select>
            <input type="date" id="startDate" placeholder="开始日期">
            <input type="date" id="endDate" placeholder="结束日期">
            <button class="btn" onclick="applyFilters()">应用筛选</button>
            <button class="btn" onclick="exportCSV()">导出CSV</button>
            <button class="btn" onclick="window.print()">打印</button>
        </div>

        <div class="calendar-container">
            <table id="scheduleTable">
                <thead id="tableHead"></thead>
                <tbody id="tableBody"></tbody>
            </table>
        </div>

        <div class="legend" id="legend"></div>
    </div>

    <div class="modal" id="modal">
        <div class="modal-content">
            <h3 id="modalTitle">详情</h3>
            <div id="modalBody"></div>
            <button class="modal-close" onclick="closeModal()">关闭</button>
        </div>
    </div>

    <script>
        const dates = {dates_json};
        const shiftIds = {shifts_json};
        const nurseIds = {nurse_ids_json};
        const calendarData = {calendar_data_json};
        const nurseMap = {nurse_map_json};
        const shiftMap = {shift_map_json};

        let currentFilters = {{ dept: '', nurse: '', startDate: '', endDate: '' }};

        function init() {{
            renderTable();
            populateFilters();
            renderLegend();
        }}

        function renderTable() {{
            const thead = document.getElementById('tableHead');
            const tbody = document.getElementById('tableBody');

            // Header
            let headerHtml = '<tr><th>日期</th>';
            shiftIds.forEach(sid => {{
                headerHtml += `<th>${{shiftMap[sid] || sid}}</th>`;
            }});
            headerHtml += '</tr>';
            thead.innerHTML = headerHtml;

            // Body
            let bodyHtml = '';
            dates.forEach(date => {{
                bodyHtml += `<tr><td class="date-cell">${{date}}</td>`;
                shiftIds.forEach(sid => {{
                    const nurses = calendarData[date]?.[sid] || [];
                    let cellContent = '';
                    nurses.forEach(nid => {{
                        const name = nurseMap[nid] || nid;
                        const color = getColorForNurse(nid);
                        cellContent += `<span class="nurse-badge" style="background:${{color}}" onclick="showDetail('${{date}}', '${{sid}}', '${{nid}}')">${{name}}</span>`;
                    }});
                    bodyHtml += `<td><div class="nurse-cell">${{cellContent || '-'}}</div></td>`;
                }});
                bodyHtml += '</tr>';
            }});
            tbody.innerHTML = bodyHtml;
        }}

        function getColorForNurse(nurseId) {{
            const colors = ['#3498db', '#2ecc71', '#e74c3c', '#9b59b6', '#f39c12', '#1abc9c', '#e67e22', '#34495e', '#16a085', '#c0392b'];
            let hash = 0;
            for (let i = 0; i < nurseId.length; i++) {{
                hash = nurseId.charCodeAt(i) + ((hash << 5) - hash);
            }}
            return colors[Math.abs(hash) % colors.length];
        }}

        function populateFilters() {{
            const deptSelect = document.getElementById('deptFilter');
            const nurseSelect = document.getElementById('nurseFilter');

            nurseIds.forEach(nid => {{
                const option = document.createElement('option');
                option.value = nid;
                option.textContent = nurseMap[nid] || nid;
                nurseSelect.appendChild(option);
            }});
        }}

        function applyFilters() {{
            // Simple filter: just highlight/filter rows based on date range
            const startDate = document.getElementById('startDate').value;
            const endDate = document.getElementById('endDate').value;

            const rows = document.querySelectorAll('#tableBody tr');
            rows.forEach(row => {{
                const date = row.cells[0].textContent;
                let show = true;
                if (startDate && date < startDate) show = false;
                if (endDate && date > endDate) show = false;
                row.style.display = show ? '' : 'none';
            }});
        }}

        function exportCSV() {{
            let csv = '日期';
            shiftIds.forEach(sid => {{ csv += ',' + (shiftMap[sid] || sid); }});
            csv += '\\n';
            dates.forEach(date => {{
                csv += date;
                shiftIds.forEach(sid => {{
                    const nurses = calendarData[date]?.[sid] || [];
                    csv += ',' + nurses.map(n => nurseMap[n] || n).join('|');
                }});
                csv += '\\n';
            }});
            const blob = new Blob(['\ufeff' + csv], {{ type: 'text/csv;charset=utf-8;' }});
            const link = document.createElement('a');
            link.href = URL.createObjectURL(blob);
            link.download = 'schedule_export.csv';
            link.click();
        }}

        function showDetail(date, shiftId, nurseId) {{
            const modal = document.getElementById('modal');
            document.getElementById('modalTitle').textContent = `${{nurseMap[nurseId] || nurseId}} 的班次`;
            document.getElementById('modalBody').innerHTML = `
                <p><strong>日期：</strong>${{date}}</p>
                <p><strong>班次：</strong>${{shiftMap[shiftId] || shiftId}}</p>
                <p><strong>护士ID：</strong>${{nurseId}}</p>
            `;
            modal.style.display = 'block';
        }}

        function closeModal() {{
            document.getElementById('modal').style.display = 'none';
        }}

        function renderLegend() {{
            const legend = document.getElementById('legend');
            let html = '';
            nurseIds.slice(0, 10).forEach(nid => {{
                const color = getColorForNurse(nid);
                html += `<div class="legend-item"><span class="legend-color" style="background:${{color}}"></span>${{nurseMap[nid] || nid}}</div>`;
            }});
            legend.innerHTML = html;
        }}

        document.addEventListener('DOMContentLoaded', init);
    </script>
</body>
</html>"""


# Convenience function
def export_schedule_web(
    results: list[ScheduleResult],
    output_path: Path | str,
    nurses: Optional[list[Nurse]] = None,
    shifts: Optional[list[Shift]] = None,
    departments: Optional[list[Department]] = None,
    title: str = "护士排班表",
) -> Path:
    """Export schedule to interactive web viewer."""
    exporter = WebExporter()
    return exporter.export(results, output_path, nurses, shifts, departments, title)