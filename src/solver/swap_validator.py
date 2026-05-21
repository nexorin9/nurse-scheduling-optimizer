"""Swap validator for nurse shift exchange validation."""
from datetime import datetime
from typing import Optional

from src.models import Nurse, Shift, Swap, SwapValidationResult, ScheduleResult


class SwapValidator:
    """Validates shift swaps between nurses."""

    def __init__(
        self,
        nurses: list[Nurse],
        shifts: list[Shift],
        existing_results: list[ScheduleResult],
        day_list: list[str],
        min_rest_hours: int = 12,
    ):
        self.nurses = nurses
        self.shifts = shifts
        self.existing_results = existing_results
        self.day_list = day_list
        self.min_rest_hours = min_rest_hours

        self.nurse_map = {n.id: n for n in nurses}
        self.shift_map = {s.id: s for s in shifts}

    def validate_swap(self, swap: Swap) -> SwapValidationResult:
        """Validate if a swap is legal and doesn't violate constraints."""
        conflicts: list[str] = []
        warnings: list[str] = []

        # Check nurses exist
        if swap.nurse_a not in self.nurse_map:
            conflicts.append(f"护士A (ID: {swap.nurse_a}) 不存在")
        if swap.nurse_b not in self.nurse_map:
            conflicts.append(f"护士B (ID: {swap.nurse_b}) 不存在")

        if conflicts:
            return SwapValidationResult(valid=False, conflicts=conflicts, warnings=warnings)

        # Check date is valid
        if swap.date not in self.day_list:
            conflicts.append(f"日期 {swap.date} 不在排班范围内")

        # Check shift exists
        if swap.shift_id not in self.shift_map:
            conflicts.append(f"班次 (ID: {swap.shift_id}) 不存在")

        if conflicts:
            return SwapValidationResult(valid=False, conflicts=conflicts, warnings=warnings)

        nurse_a = self.nurse_map[swap.nurse_a]
        nurse_b = self.nurse_map[swap.nurse_b]
        shift = self.shift_map[swap.shift_id]

        # Get current assignments for both nurses on that date+shift
        a_assignment = self._get_assignment(swap.nurse_a, swap.date, swap.shift_id)
        b_assignment = self._get_assignment(swap.nurse_b, swap.date, swap.shift_id)

        if a_assignment is None:
            warnings.append(f"护士 {nurse_a.name} 在 {swap.date} {shift.name} 没有班次")
        if b_assignment is None:
            warnings.append(f"护士 {nurse_b.name} 在 {swap.date} {shift.name} 没有班次")

        # Check skill requirements
        if shift.required_skills:
            if not all(s in nurse_a.skills for s in shift.required_skills):
                conflicts.append(f"护士 {nurse_a.name} 缺少必要技能: {shift.required_skills}")
            if not all(s in nurse_b.skills for s in shift.required_skills):
                conflicts.append(f"护士 {nurse_b.name} 缺少必要技能: {shift.required_skills}")

        # Check exemptions
        if nurse_a.exempted:
            warnings.append(f"护士 {nurse_a.name} 目前处于豁免状态")
        if nurse_b.exempted:
            warnings.append(f"护士 {nurse_b.name} 目前处于豁免状态")

        # Check rest between shifts (if swapping shifts on consecutive days)
        conflicts.extend(self._check_rest_violation(swap.nurse_a))
        conflicts.extend(self._check_rest_violation(swap.nurse_b))

        return SwapValidationResult(
            valid=len(conflicts) == 0,
            conflicts=conflicts,
            warnings=warnings,
        )

    def _get_assignment(
        self, nurse_id: str, date: str, shift_id: str
    ) -> Optional[ScheduleResult]:
        """Get current assignment for a nurse on a specific date and shift."""
        for result in self.existing_results:
            if result.nurse_id == nurse_id and result.date == date and result.shift_id == shift_id:
                return result
        return None

    def _check_rest_violation(self, nurse_id: str) -> list[str]:
        """Check if nurse has adequate rest between shifts."""
        violations: list[str] = []

        # Get all shifts for this nurse
        nurse_shifts = [
            r for r in self.existing_results
            if r.nurse_id == nurse_id
        ]

        # Sort by date
        nurse_shifts.sort(key=lambda x: x.date)

        for i, current in enumerate(nurse_shifts):
            for j, other in enumerate(nurse_shifts):
                if i == j:
                    continue
                if self._shifts_too_close(current, other):
                    violations.append(
                        f"护士 {self.nurse_map[nurse_id].name}: "
                        f"{current.date} {self.shift_map[current.shift_id].name} 与 "
                        f"{other.date} {self.shift_map[other.shift_id].name} 间隔不足 {self.min_rest_hours} 小时"
                    )

        return violations

    def _shifts_too_close(self, shift1: ScheduleResult, shift2: ScheduleResult) -> bool:
        """Check if two shifts are too close in time."""
        s1 = self.shift_map.get(shift1.shift_id)
        s2 = self.shift_map.get(shift2.shift_id)
        if not s1 or not s2:
            return False

        try:
            d1 = datetime.strptime(shift1.date, "%Y-%m-%d")
            d2 = datetime.strptime(shift2.date, "%Y-%m-%d")

            # Only check consecutive days
            if abs((d2 - d1).days) != 1:
                return False

            end1 = datetime.strptime(s1.end_time, "%H:%M")
            start2 = datetime.strptime(s2.start_time, "%H:%M")

            # If start2 is before end1, shifts overlap
            if start2 < end1:
                return True

            gap = (start2 - end1).total_seconds() / 3600
            return 0 <= gap < self.min_rest_hours
        except ValueError:
            return False

    def execute_swap(self, swap: Swap) -> list[ScheduleResult]:
        """
        Execute a swap and return new schedule results.
        Note: This returns the modified assignments, not a full re-solve.
        """
        results: list[ScheduleResult] = []

        for result in self.existing_results:
            if result.date == swap.date and result.shift_id == swap.shift_id:
                if result.nurse_id == swap.nurse_a:
                    results.append(ScheduleResult(
                        date=result.date,
                        shift_id=result.shift_id,
                        nurse_id=swap.nurse_b,
                        covered=result.covered,
                    ))
                elif result.nurse_id == swap.nurse_b:
                    results.append(ScheduleResult(
                        date=result.date,
                        shift_id=result.shift_id,
                        nurse_id=swap.nurse_a,
                        covered=result.covered,
                    ))
                else:
                    results.append(result)
            else:
                results.append(result)

        return results