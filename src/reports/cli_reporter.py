"""CLI Reporter using Rich for colorful console output."""
from typing import Optional

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.tree import Tree

from src.models import ScheduleResult, Nurse, Shift


class CLIReporter:
    """Generate colorful CLI reports using Rich library."""

    def __init__(self, console: Optional[Console] = None):
        self.console = console or Console()

    def print_summary(
        self,
        results: list[ScheduleResult],
        nurses: list[Nurse],
        shifts: list[Shift],
        stats: Optional[dict] = None,
    ) -> None:
        """Print overall scheduling summary."""
        # Count statistics
        total_assignments = len(results)
        date_set = set(r.date for r in results)
        shift_counts: dict[str, int] = {}
        nurse_counts: dict[str, int] = {}
        uncovered: list[ScheduleResult] = []

        for r in results:
            shift_counts[r.shift_id] = shift_counts.get(r.shift_id, 0) + 1
            nurse_counts[r.nurse_id] = nurse_counts.get(r.nurse_id, 0) + 1
            if not r.covered:
                uncovered.append(r)

        # Print summary panel
        summary_text = [
            f"[bold]总班次分配:[/bold] {total_assignments}",
            f"[bold]涉及天数:[/bold] {len(date_set)}",
            f"[bold]未覆盖班次:[/bold] {len(uncovered)}",
        ]
        if stats:
            summary_text.extend([
                f"[bold]求解状态:[/bold] {stats.get('status', 'unknown')}",
                f"[bold]求解时间:[/bold] {stats.get('solve_time', 0):.2f}s",
            ])

        self.console.print(Panel(
            "\n".join(summary_text),
            title="排班概要",
            border_style="cyan",
        ))

    def print_shift_coverage(
        self,
        results: list[ScheduleResult],
        shifts: list[Shift],
    ) -> None:
        """Print shift coverage statistics."""
        shift_map = {s.id: s for s in shifts}

        table = Table(title="班次覆盖统计", show_header=True, header_style="bold cyan")
        table.add_column("班次", style="magenta")
        table.add_column("名称", style="white")
        table.add_column("分配次数", style="green", justify="right")

        for shift_id, count in sorted([
            (r.shift_id, sum(1 for x in results if x.shift_id == r.shift_id))
            for r in results
        ]):
            if shift_id not in shift_map:
                continue
            shift = shift_map[shift_id]
            table.add_row(shift_id, shift.name, str(count))

        # Deduplicate for display
        seen = set()
        final_table = Table(title="班次覆盖统计", show_header=True, header_style="bold cyan")
        final_table.add_column("班次", style="magenta")
        final_table.add_column("名称", style="white")
        final_table.add_column("分配次数", style="green", justify="right")

        for r in results:
            if r.shift_id in seen:
                continue
            seen.add(r.shift_id)
            count = sum(1 for x in results if x.shift_id == r.shift_id)
            shift = shift_map.get(r.shift_id)
            final_table.add_row(r.shift_id, shift.name if shift else r.shift_id, str(count))

        self.console.print(final_table)

    def print_nurse_workload(
        self,
        results: list[ScheduleResult],
        nurses: list[Nurse],
    ) -> None:
        """Print nurse workload distribution."""
        nurse_map = {n.id: n for n in nurses}

        table = Table(title="护士工作量统计", show_header=True, header_style="bold cyan")
        table.add_column("护士ID", style="cyan")
        table.add_column("姓名", style="white")
        table.add_column("值班次数", style="green", justify="right")

        # Count per nurse
        nurse_workload: dict[str, int] = {}
        for r in results:
            nurse_workload[r.nurse_id] = nurse_workload.get(r.nurse_id, 0) + 1

        for nurse_id, count in sorted(nurse_workload.items(), key=lambda x: -x[1]):
            nurse = nurse_map.get(nurse_id)
            name = nurse.name if nurse else nurse_id
            table.add_row(nurse_id, name, str(count))

        self.console.print(table)

    def print_uncovered_shifts(
        self,
        results: list[ScheduleResult],
        shifts: list[Shift],
    ) -> None:
        """Print list of uncovered shifts."""
        uncovered = [r for r in results if not r.covered]
        if not uncovered:
            self.console.print("[green]✓ 所有班次均已覆盖[/green]")
            return

        table = Table(title="未覆盖班次", show_header=True, header_style="bold red")
        table.add_column("日期", style="cyan")
        table.add_column("班次", style="magenta")
        table.add_column("护士", style="yellow")

        for r in uncovered:
            table.add_row(r.date, r.shift_id, r.nurse_id or "待安排")

        self.console.print(table)

    def print_conflicts(
        self,
        conflicts: list[dict],
    ) -> None:
        """Print constraint violations."""
        if not conflicts:
            self.console.print("[green]✓ 无约束冲突[/green]")
            return

        tree = Tree("[bold red]约束冲突详情[/bold red]")

        for conflict in conflicts:
            desc = conflict.get("description", "未知冲突")
            severity = conflict.get("severity", "warning")
            style = "red" if severity == "error" else "yellow"
            tree.add(f"[{style}]{desc}[/{style}]")

        self.console.print(tree)

    def print_full_report(
        self,
        results: list[ScheduleResult],
        nurses: list[Nurse],
        shifts: list[Shift],
        stats: Optional[dict] = None,
        conflicts: Optional[list[dict]] = None,
    ) -> None:
        """Print complete scheduling report."""
        self.console.print("\n[bold cyan]═══ 护士排班报告 ═══[/bold cyan]\n")

        self.print_summary(results, nurses, shifts, stats)
        self.console.print()

        self.print_shift_coverage(results, shifts)
        self.console.print()

        self.print_nurse_workload(results, nurses)
        self.console.print()

        if conflicts:
            self.print_conflicts(conflicts)
            self.console.print()

        self.print_uncovered_shifts(results, shifts)