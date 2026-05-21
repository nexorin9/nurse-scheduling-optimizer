"""Schedule Visualizer for detecting and displaying conflicts."""
from typing import Optional

from rich.console import Console
from rich.table import Table
from rich.tree import Tree

from src.models import ScheduleResult, Nurse, Shift, Constraint


class ScheduleVisualizer:
    """Visualize schedule and detect conflicts."""

    def __init__(self, console: Optional[Console] = None):
        self.console = console or Console()

    def detect_conflicts(
        self,
        results: list[ScheduleResult],
        nurses: list[Nurse],
        shifts: list[Shift],
        constraints: list[Constraint],
    ) -> list[dict]:
        """
        Detect constraint violations in schedule results.

        Returns:
            List of conflict dictionaries with description, severity, etc.
        """
        conflicts: list[dict] = []

        shift_map = {s.id: s for s in shifts}

        # Check for double booking (same nurse, same day, overlapping shifts)
        daily_nurse_shifts: dict[str, dict[str, set[str]]] = {}
        for r in results:
            key = f"{r.date}:{r.nurse_id}"
            if key not in daily_nurse_shifts:
                daily_nurse_shifts[key] = {"shifts": set(), "date": r.date, "nurse_id": r.nurse_id}
            daily_nurse_shifts[key]["shifts"].add(r.shift_id)

        # A nurse should not have multiple shifts on same day (simplified)
        for key, data in daily_nurse_shifts.items():
            if len(data["shifts"]) > 1:
                conflicts.append({
                    "type": "double_booking",
                    "nurse_id": data["nurse_id"],
                    "date": data["date"],
                    "description": f'护士 {data["nurse_id"]} 在 {data["date"]} 被安排多个班次: {", ".join(data["shifts"])}',
                    "severity": "error",
                })

        # Check minimum rest between shifts (if night shift followed by day shift same nurse)
        # This is a simplified check - real implementation would use actual times
        for nurse in nurses:
            nurse_results = [r for r in results if r.nurse_id == nurse.id]
            dates = sorted(set(r.date for r in nurse_results))

            for i, date in enumerate(dates):
                if i == 0:
                    continue
                # Check if there was a night shift on previous day
                prev_date = dates[i - 1]
                prev_shifts = {r.shift_id for r in nurse_results if r.date == prev_date}
                curr_shifts = {r.shift_id for r in nurse_results if r.date == date}

                # If nurse had night shift and has any shift next day, might violate rest
                for prev_shift in prev_shifts:
                    for curr_shift in curr_shifts:
                        shift_type_prev = shift_map.get(prev_shift)
                        shift_type_curr = shift_map.get(curr_shift)
                        if shift_type_prev and shift_type_curr:
                            from src.models.shift import ShiftType
                            if (shift_type_prev.shift_type == ShiftType.NIGHT and
                                    shift_type_curr.shift_type == ShiftType.DAY):
                                conflicts.append({
                                    "type": "insufficient_rest",
                                    "nurse_id": nurse.id,
                                    "date": date,
                                    "description": f'护士 {nurse.id} 夜班后次日 ({date}) 安排白班，可能休息不足',
                                    "severity": "warning",
                                })

        # Check coverage requirements
        for shift in shifts:
            shift_results = [r for r in results if r.shift_id == shift.id]
            if len(shift_results) < shift.required_count:
                conflicts.append({
                    "type": "insufficient_coverage",
                    "shift_id": shift.id,
                    "description": f'班次 {shift.id} 需要 {shift.required_count} 人，实际 {len(shift_results)} 人',
                    "severity": "error",
                })

        # Check uncovered shifts
        for r in results:
            if not r.covered:
                conflicts.append({
                    "type": "uncovered",
                    "shift_id": r.shift_id,
                    "date": r.date,
                    "description": f'班次 {r.shift_id} 在 {r.date} 无人覆盖',
                    "severity": "error",
                })

        return conflicts

    def print_conflict_report(self, conflicts: list[dict]) -> None:
        """Print conflict report to console."""
        if not conflicts:
            self.console.print("[green]✓ 未检测到冲突[/green]")
            return

        # Group by severity
        errors = [c for c in conflicts if c.get("severity") == "error"]
        warnings = [c for c in conflicts if c.get("severity") == "warning"]

        if errors:
            error_table = Table(
                title=f"❌ 错误 ({len(errors)} 项)",
                show_header=True,
                header_style="bold red",
            )
            error_table.add_column("类型", style="red")
            error_table.add_column("描述", style="white")

            for c in errors:
                error_table.add_row(c.get("type", ""), c.get("description", ""))

            self.console.print(error_table)

        if warnings:
            warning_table = Table(
                title=f"⚠️ 警告 ({len(warnings)} 项)",
                show_header=True,
                header_style="bold yellow",
            )
            warning_table.add_column("类型", style="yellow")
            warning_table.add_column("描述", style="white")

            for c in warnings:
                warning_table.add_row(c.get("type", ""), c.get("description", ""))

            self.console.print(warning_table)

    def visualize_schedule_timeline(
        self,
        results: list[ScheduleResult],
        nurses: list[Nurse],
        shifts: list[Shift],
    ) -> None:
        """Print a simple timeline visualization of the schedule."""
        nurse_map = {n.id: n for n in nurses}
        shift_map = {s.id: s for s in shifts}

        # Group by date
        by_date: dict[str, list[ScheduleResult]] = {}
        for r in results:
            if r.date not in by_date:
                by_date[r.date] = []
            by_date[r.date].append(r)

        tree = Tree("📅 排班时间线")

        for date in sorted(by_date.keys()):
            date_results = by_date[date]
            date_node = tree.add(f"[bold cyan]{date}[/bold cyan]")

            # Group by shift
            by_shift: dict[str, list[ScheduleResult]] = {}
            for r in date_results:
                if r.shift_id not in by_shift:
                    by_shift[r.shift_id] = []
                by_shift[r.shift_id].append(r)

            for shift_id in sorted(by_shift.keys()):
                shift_results = by_shift[shift_id]
                shift = shift_map.get(shift_id)
                shift_name = shift.name if shift else shift_id
                shift_node = date_node.add(f"[magenta]{shift_name}[/magenta]")

                for r in shift_results:
                    nurse = nurse_map.get(r.nurse_id)
                    nurse_name = nurse.name if nurse else r.nurse_id
                    status = "✓" if r.covered else "✗"
                    shift_node.add(f"{status} {nurse_name}")

        self.console.print(tree)

    def generate_conflict_summary(
        self,
        conflicts: list[dict],
    ) -> dict:
        """Generate a summary of conflicts by type."""
        summary: dict[str, int] = {}
        for c in conflicts:
            conflict_type = c.get("type", "unknown")
            summary[conflict_type] = summary.get(conflict_type, 0) + 1
        return summary