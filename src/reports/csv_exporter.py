"""CSV Exporter for schedule results."""
from pathlib import Path
from typing import Optional

from src.models import ScheduleResult, Nurse, Shift


class CSVExporter:
    """Export schedule results to CSV format."""

    def export(
        self,
        results: list[ScheduleResult],
        output_path: Path | str,
        nurses: Optional[list[Nurse]] = None,
        shifts: Optional[list[Shift]] = None,
        include_header: bool = True,
    ) -> Path:
        """
        Export schedule results to CSV file.

        Args:
            results: List of schedule assignments
            output_path: Output file path
            nurses: Optional nurse list for name lookup
            shifts: Optional shift list for name lookup
            include_header: Whether to include header row

        Returns:
            Path to the exported file
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        nurse_map = {n.id: n for n in nurses} if nurses else {}
        shift_map = {s.id: s for s in shifts} if shifts else {}

        lines: list[str] = []
        if include_header:
            lines.append("date,shift_id,shift_name,nurse_id,nurse_name,covered")

        for r in results:
            shift = shift_map.get(r.shift_id)
            nurse = nurse_map.get(r.nurse_id)
            shift_name = shift.name if shift else ""
            nurse_name = nurse.name if nurse else ""
            lines.append(
                f"{r.date},{r.shift_id},{shift_name},{r.nurse_id},{nurse_name},{r.covered}"
            )

        output_path.write_text("\n".join(lines), encoding="utf-8")
        return output_path

    def export_matrix(
        self,
        results: list[ScheduleResult],
        output_path: Path | str,
        day_list: list[str],
        shift_ids: list[str],
        nurse_ids: list[str],
    ) -> Path:
        """
        Export schedule as a matrix (days x shifts) with nurse assignments.

        Args:
            results: List of schedule assignments
            output_path: Output file path
            day_list: List of dates
            shift_ids: List of shift IDs
            nurse_ids: List of nurse IDs

        Returns:
            Path to the exported file
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Build assignment matrix: matrix[day_idx][shift_idx] = nurse_id
        matrix: dict[str, dict[str, str]] = {
            day: {shift: "" for shift in shift_ids}
            for day in day_list
        }

        for r in results:
            if r.date in matrix and r.shift_id in matrix[r.date]:
                matrix[r.date][r.shift_id] = r.nurse_id

        lines: list[str] = []

        # Header: empty corner + day columns
        header = ["日期"] + shift_ids
        lines.append(",".join(header))

        # Data rows
        for day in day_list:
            row = [day]
            for shift in shift_ids:
                nurse = matrix[day].get(shift, "")
                row.append(nurse if nurse else "-")
            lines.append(",".join(row))

        output_path.write_text("\n".join(lines), encoding="utf-8")
        return output_path

    def export_summary(
        self,
        results: list[ScheduleResult],
        output_path: Path | str,
        nurses: Optional[list[Nurse]] = None,
    ) -> Path:
        """
        Export summary statistics per nurse.

        Args:
            results: List of schedule assignments
            output_path: Output file path
            nurses: Optional nurse list

        Returns:
            Path to the exported file
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        nurse_map = {n.id: n for n in nurses} if nurses else {}

        # Count assignments per nurse
        nurse_counts: dict[str, int] = {}

        for r in results:
            nurse_counts[r.nurse_id] = nurse_counts.get(r.nurse_id, 0) + 1

        lines = ["nurse_id,nurse_name,total_assignments"]

        for nurse_id, count in sorted(nurse_counts.items(), key=lambda x: -x[1]):
            nurse = nurse_map.get(nurse_id)
            name = nurse.name if nurse else ""
            lines.append(f"{nurse_id},{name},{count}")

        output_path.write_text("\n".join(lines), encoding="utf-8")
        return output_path