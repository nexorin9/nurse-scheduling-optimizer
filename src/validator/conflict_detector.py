"""Conflict detector for pre-solving validation."""
from dataclasses import dataclass, field

from src.models import Nurse, Shift, Department, Constraint


@dataclass
class ConflictReport:
    """Report of detected conflicts."""

    has_conflicts: bool = False
    coverage_issues: list[str] = field(default_factory=list)
    constraint_conflicts: list[str] = field(default_factory=list)
    infeasible_constraints: list[str] = field(default_factory=list)
    suggestions: list[str] = field(default_factory=list)

    def add_coverage_issue(self, issue: str) -> None:
        """Add a coverage issue."""
        self.coverage_issues.append(issue)
        self.has_conflicts = True

    def add_constraint_conflict(self, conflict: str) -> None:
        """Add a constraint conflict."""
        self.constraint_conflicts.append(conflict)
        self.has_conflicts = True

    def add_infeasible(self, msg: str) -> None:
        """Add an infeasibility message."""
        self.infeasible_constraints.append(msg)
        self.has_conflicts = True

    def add_suggestion(self, suggestion: str) -> None:
        """Add a suggestion."""
        self.suggestions.append(suggestion)

    def format_report(self) -> str:
        """Format the report as a string."""
        lines = []
        if not self.has_conflicts:
            lines.append("✓ 配置检查通过，未发现冲突")
            return "\n".join(lines)

        lines.append("✗ 发现以下配置冲突：\n")

        if self.coverage_issues:
            lines.append("【覆盖不足】")
            for issue in self.coverage_issues:
                lines.append(f"  • {issue}")
            lines.append("")

        if self.constraint_conflicts:
            lines.append("【约束冲突】")
            for conflict in self.constraint_conflicts:
                lines.append(f"  • {conflict}")
            lines.append("")

        if self.infeasible_constraints:
            lines.append("【不可行约束】")
            for msg in self.infeasible_constraints:
                lines.append(f"  • {msg}")
            lines.append("")

        if self.suggestions:
            lines.append("【整改建议】")
            for suggestion in self.suggestions:
                lines.append(f"  • {suggestion}")
            lines.append("")

        return "\n".join(lines)


class ConflictDetector:
    """Detect configuration conflicts before solving."""

    def __init__(
        self,
        nurses: list[Nurse],
        shifts: list[Shift],
        departments: list[Department],
        constraints: list[Constraint],
        day_list: list[str],
    ):
        self.nurses = nurses
        self.shifts = shifts
        self.departments = departments
        self.constraints = constraints
        self.day_list = day_list
        self.report = ConflictReport()

    def check_all(self) -> ConflictReport:
        """Run all conflict checks."""
        self.coverage_check()
        self.constraint_conflict_check()
        self.infeasible_constraint_check()
        return self.report

    def coverage_check(self) -> None:
        """Check if nurse coverage is sufficient."""
        if not self.shifts or not self.nurses or not self.day_list:
            self.report.add_coverage_issue("配置数据不完整（护士、班次、天数列表为空）")
            return

        active_nurses = [n for n in self.nurses if not n.exempted]
        if not active_nurses:
            self.report.add_coverage_issue("无可参与排班的护士（全部豁免或无护士数据）")
            self.report.add_suggestion("请检查护士数据，确认有正常参与排班的护士")
            return

        total_nurse_days = len(active_nurses) * len(self.day_list)

        total_required = sum(
            shift.required_count * len(self.day_list) for shift in self.shifts
        )

        if total_nurse_days < total_required:
            self.report.add_coverage_issue(
                f"护士数量不足：{len(active_nurses)} 名护士 × {len(self.day_list)} 天 "
                f"= {total_nurse_days} 人次，但需要 {total_required} 人次覆盖"
            )
            self.report.add_suggestion(
                f"增加 {total_required - total_nurse_days} 名护士，或减少班次覆盖要求"
            )

        for dept in self.departments:
            dept_nurses = [n for n in self.nurses if n.department == dept.id and not n.exempted]
            if not dept_nurses:
                continue

            for shift in self.shifts:
                required = shift.required_count * len(self.day_list)
                available = len(dept_nurses) * len(self.day_list)
                if available < required:
                    self.report.add_coverage_issue(
                        f"科室 '{dept.id}' 的护士数量不足以覆盖班次 '{shift.id}'"
                    )
                    self.report.add_suggestion(
                        f"科室 '{dept.id}' 需要至少 {required // len(self.day_list)} 名护士 "
                        f"来满足 '{shift.id}' 班次的覆盖要求"
                    )

        for shift in self.shifts:
            for nurse in active_nurses:
                if shift.required_skills:
                    has_all = all(skill in nurse.skills for skill in shift.required_skills)
                    if not has_all:
                        self.report.add_coverage_issue(
                            f"护士 '{nurse.id}' 缺少班次 '{shift.id}' 所需技能："
                            f" {shift.required_skills}"
                        )

    def constraint_conflict_check(self) -> None:
        """Check for conflicting constraints."""
        rest_params = None
        max_shifts_params = None
        exemption_nurse_ids = set()
        leave_nurse_ids = set()

        for c in self.constraints:
            ctype = c.type if isinstance(c.type, str) else c.type.value

            if ctype == "rest_between_shifts":
                rest_params = c.parameters
            elif ctype == "max_shifts_per_nurse":
                max_shifts_params = c.parameters
            elif ctype == "exemption":
                exemption_nurse_ids.update(c.parameters.get("exempted_nurse_ids", []))
            elif ctype == "leave":
                for req in c.parameters.get("leave_requests", []):
                    if isinstance(req, dict):
                        leave_nurse_ids.add(req.get("nurse_id", ""))
                    else:
                        leave_nurse_ids.add(str(req))

        if rest_params and max_shifts_params:
            max_shifts = max_shifts_params.get("max_shifts", 5)
            # Only flag if max_shifts is absurdly high (per week > 20)
            if max_shifts > 20:
                self.report.add_constraint_conflict(
                    f"最大班次限制（{max_shifts}）设置过高，可能无法满足"
                )

        active_nurse_count = len([n for n in self.nurses if not n.exempted])

        for c in self.constraints:
            ctype = c.type if isinstance(c.type, str) else c.type.value
            if ctype == "min_coverage":
                min_count = c.parameters.get("min_count", 1)
                total_needed = min_count * len(self.shifts) * len(self.day_list)
                if active_nurse_count * len(self.day_list) < total_needed:
                    self.report.add_constraint_conflict(
                        f"最小覆盖人数（{min_count}）× 班次数量（{len(self.shifts)}）× "
                        f"天数（{len(self.day_list)}）= {total_needed} 人次，"
                        f"但只有 {active_nurse_count * len(self.day_list)} 人次可用"
                    )

        conflicting_exempt = exemption_nurse_ids & leave_nurse_ids
        if conflicting_exempt:
            self.report.add_constraint_conflict(
                f"以下护士同时被豁免和请假：{conflicting_exempt}"
            )

    def infeasible_constraint_check(self) -> None:
        """Check for explicitly infeasible constraint combinations."""
        if len(self.day_list) < 1:
            self.report.add_infeasible("天数列表为空，无法进行排班")
            return

        consecutive_params = None
        for c in self.constraints:
            ctype = c.type if isinstance(c.type, str) else c.type.value
            if ctype == "consecutive_night_limit":
                consecutive_params = c.parameters
                break

        if consecutive_params:
            max_consecutive = consecutive_params.get("max_consecutive_nights", 2)
            night_count = sum(1 for s in self.shifts if str(s.shift_type) == "night")

            if night_count > 0 and max_consecutive < 1:
                self.report.add_infeasible(
                    f"连续夜班限制（max_consecutive_nights={max_consecutive}）必须至少为1"
                )

        night_shifts = [s for s in self.shifts if str(s.shift_type) == "night"]
        if night_shifts:
            rest_params = None
            for c in self.constraints:
                ctype = c.type if isinstance(c.type, str) else c.type.value
                if ctype == "rest_between_shifts":
                    rest_params = c.parameters
                    break
            if rest_params:
                min_rest = rest_params.get("min_rest_hours", 12)
                for shift in night_shifts:
                    try:
                        from datetime import datetime
                        end = datetime.strptime(shift.end_time, "%H:%M")
                        start = datetime.strptime(shift.start_time, "%H:%M")
                        duration = (end - start).total_seconds() / 3600
                        if duration + min_rest > 24:
                            self.report.add_infeasible(
                                f"夜班 '{shift.id}' 时长（{duration}h）加上最小休息时间（{min_rest}h）"
                                f"超过24小时，不可能在同一护士上连续安排"
                            )
                    except ValueError:
                        pass

        skill_conflicts = []
        for shift in self.shifts:
            if shift.required_skills:
                nurses_with_skill = [
                    n for n in self.nurses
                    if not n.exempted and all(s in n.skills for s in shift.required_skills)
                ]
                if len(nurses_with_skill) < shift.required_count:
                    skill_conflicts.append(
                        f"班次 '{shift.id}' 需要 {shift.required_count} 名有技能护士 "
                        f"({shift.required_skills})，但只有 {len(nurses_with_skill)} 名护士具备"
                    )

        if skill_conflicts:
            for conflict in skill_conflicts:
                self.report.add_infeasible(conflict)
                self.report.add_suggestion(
                    "为该班次添加更多具备相应技能的护士，或降低 required_count"
                )


def detect_conflicts(
    nurses: list[Nurse],
    shifts: list[Shift],
    departments: list[Department],
    constraints: list[Constraint],
    day_list: list[str],
) -> ConflictReport:
    """Convenience function to detect conflicts."""
    detector = ConflictDetector(nurses, shifts, departments, constraints, day_list)
    return detector.check_all()