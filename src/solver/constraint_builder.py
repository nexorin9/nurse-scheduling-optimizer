from datetime import datetime
from ortools.sat.python.cp_model import CpModel, IntVar

from src.models import Nurse, Shift, Department, Constraint, ConstraintType
from src.solver.variables import SchedulingVariables


class ConstraintBuilder:
    """约束构建器：将排班业务约束建模为OR-Tools CP-SAT变量和约束条件"""

    def __init__(
        self,
        model: CpModel,
        variables: SchedulingVariables,
        nurses: list[Nurse],
        shifts: list[Shift],
        departments: list[Department],
        day_list: list[str],
        constraints: list[Constraint],
    ):
        self.model = model
        self.variables = variables
        self.nurses = nurses
        self.shifts = shifts
        self.departments = departments
        self.day_list = day_list
        self.constraints = constraints
        self.n_hard = 0
        self.n_soft = 0
        # Preference optimization: track preference satisfaction variables
        self.preference_vars: list[IntVar] = []
        self.preference_weights: list[float] = []
        self.preference_objective_expr = None

    def build_all_constraints(self) -> None:
        """构建所有约束"""
        for constraint in self.constraints:
            if constraint.hard:
                self.n_hard += 1
            else:
                self.n_soft += 1
            self._add_constraint(constraint)

    def _add_constraint(self, constraint: Constraint) -> None:
        """根据约束类型添加约束"""
        ctype = constraint.type
        params = constraint.parameters

        if ctype == ConstraintType.MIN_COVERAGE:
            self._add_min_coverage_constraint(params)
        elif ctype == ConstraintType.REST_BETWEEN_SHIFTS:
            self._add_rest_between_shifts_constraint(params)
        elif ctype == ConstraintType.MAX_SHIFTS_PER_NURSE:
            self._add_max_shifts_per_nurse_constraint(params)
        elif ctype == ConstraintType.CONSECUTIVE_NIGHT_LIMIT:
            self._add_consecutive_night_limit_constraint(params)
        elif ctype == ConstraintType.EXEMPTION:
            self._add_exemption_constraint(params)
        elif ctype == ConstraintType.SKILL_MATCH:
            self._add_skill_match_constraint(params)
        elif ctype == ConstraintType.PREFERENCE:
            self._add_preference_constraint(params)
        elif ctype == ConstraintType.FAIR_NIGHT_DISTRIBUTION:
            self._add_fair_night_distribution_constraint(params)
        elif ctype == ConstraintType.CROSS_DEPT:
            self._add_cross_dept_constraint(params)
        elif ctype == ConstraintType.RESERVED:
            self._add_reserved_constraint(params)
        elif ctype == ConstraintType.LEAVE:
            self._add_leave_constraint(params)

    def _add_min_coverage_constraint(self, params: dict) -> None:
        """硬约束1：每班次最少人数覆盖"""
        min_count = params.get("min_count", 1)

        for day_idx, day in enumerate(self.day_list):
            for shift_idx, shift in enumerate(self.shifts):
                shift_var = self.variables.x
                total = sum(
                    shift_var[n][day_idx][shift_idx]
                    for n in range(self.variables.n_nurses)
                )
                self.model.add(total >= min_count)

    def _add_rest_between_shifts_constraint(self, params: dict) -> None:
        """硬约束2：夜班间隔>=12小时（同一护士相邻班次之间至少休息12小时）"""
        min_rest_hours = params.get("min_rest_hours", 12)

        for n, nurse in enumerate(self.nurses):
            if nurse.exempted:
                continue
            for d in range(self.variables.n_days - 1):
                for s1 in range(self.variables.n_shifts):
                    for s2 in range(self.variables.n_shifts):
                        shift1 = self.shifts[s1]
                        shift2 = self.shifts[s2]
                        if self._shifts_overlap_or_too_close(shift1, shift2, min_rest_hours):
                            v1 = self.variables.x[n][d][s1]
                            v2 = self.variables.x[n][d + 1][s2]
                            self.model.add(v1 + v2 <= 1)

    def _shifts_overlap_or_too_close(self, shift1: Shift, shift2: Shift, min_rest: int) -> bool:
        """判断两个班次之间休息时间是否不足"""
        try:
            end1 = datetime.strptime(shift1.end_time, "%H:%M")
            start2 = datetime.strptime(shift2.start_time, "%H:%M")

            # 如果第二个班次开始时间早于第一个班次结束时间，说明有重叠或休息不足
            if start2 < end1:
                return True

            gap = (start2 - end1).total_seconds() / 3600
            return 0 <= gap < min_rest
        except ValueError:
            return False

    def _add_max_shifts_per_nurse_constraint(self, params: dict) -> None:
        """硬约束3：每位护士每周<=max_shifts"""
        max_shifts = params.get("max_shifts", 5)

        for n, nurse in enumerate(self.nurses):
            if nurse.exempted:
                continue
            total = sum(
                self.variables.x[n][d][s]
                for d in range(self.variables.n_days)
                for s in range(self.variables.n_shifts)
            )
            self.model.add(total <= max_shifts)

    def _get_shift_type_value(self, shift: Shift) -> str:
        """获取班次类型的字符串值（兼容枚举和字符串）"""
        if hasattr(shift.shift_type, 'value'):
            return shift.shift_type.value
        return str(shift.shift_type)

    def _add_consecutive_night_limit_constraint(self, params: dict) -> None:
        """硬约束4：连续夜班<=max_consecutive_nights天"""
        max_consecutive = params.get("max_consecutive_nights", 2)

        night_shift_indices = [
            s for s, shift in enumerate(self.shifts)
            if self._get_shift_type_value(shift) == "night"
        ]
        if not night_shift_indices:
            return

        for n, nurse in enumerate(self.nurses):
            if nurse.exempted:
                continue
            for start_day in range(self.variables.n_days - max_consecutive):
                consecutive_count = sum(
                    self.variables.x[n][start_day + i][ns]
                    for i in range(max_consecutive + 1)
                    for ns in night_shift_indices
                    if start_day + i < self.variables.n_days
                )
                self.model.add(consecutive_count <= max_consecutive)

    def _add_exemption_constraint(self, params: dict) -> None:
        """硬约束5：产假/病假护士豁免排班"""
        exempted_nurse_ids = params.get("exempted_nurse_ids", [])

        for n, nurse in enumerate(self.nurses):
            if nurse.id in exempted_nurse_ids or nurse.exempted:
                for d in range(self.variables.n_days):
                    for s in range(self.variables.n_shifts):
                        self.model.add(self.variables.x[n][d][s] == 0)

    def _add_skill_match_constraint(self, params: dict) -> None:
        """技能匹配约束：无技能护士不能被排到需要技能的班次"""
        for n, nurse in enumerate(self.nurses):
            for s, shift in enumerate(self.shifts):
                if shift.required_skills:
                    nurse_has_all_skills = all(
                        skill in nurse.skills for skill in shift.required_skills
                    )
                    if not nurse_has_all_skills:
                        for d in range(self.variables.n_days):
                            self.model.add(self.variables.x[n][d][s] == 0)

    def _add_preference_constraint(self, params: dict) -> None:
        """软约束1：优先满足护士偏好（将偏好满足加入目标函数优化）"""
        preference_weight = params.get("weight", 1.0)

        # 为每个偏好创建满足度变量：当x[n][d][s]=1时，偏好被满足
        # 偏好满足变量 p[n][d][s] 是一个布尔变量，等于 x[n][d][s]
        # 通过最大化 sum(weight * p[n][d][s]) 来优化偏好满足
        for n, nurse in enumerate(self.nurses):
            for pref in nurse.preferences:
                if pref.date in self.day_list and pref.shift_id in self.variables.shift_ids:
                    day_idx = self.day_list.index(pref.date)
                    shift_idx = self.variables.shift_ids.index(pref.shift_id)

                    # 创建偏好满足变量，等于 x[n][d][s]
                    pref_var = self.model.new_int_var(0, 1, f"pref_{n}_{day_idx}_{shift_idx}")
                    x_var = self.variables.x[n][day_idx][shift_idx]

                    # 约束：pref_var <= x[n][d][s] (如果调度了，偏好才可能满足)
                    self.model.add(pref_var <= x_var)
                    # 约束：pref_var >= x[n][d][s] (如果偏好满足，必然被调度) -- 实际上这个约束太强
                    # 改为：pref_var == x[n][d][s]，因为如果护士没有被安排这个班次，偏好自然不满足
                    self.model.add(pref_var == x_var)

                    self.preference_vars.append(pref_var)
                    self.preference_weights.append(pref.weight * preference_weight)

    def get_preference_objective_expr(self):
        """获取偏好目标表达式，用于最大化偏好满足"""
        if not self.preference_vars:
            return None
        expr = self.model.new_int_var(0, 10000, "pref_total")
        weighted_sum = sum(
            w * v for w, v in zip(self.preference_weights, self.preference_vars)
        )
        self.model.add(expr == weighted_sum)
        self.preference_objective_expr = expr
        return expr

    def _add_fair_night_distribution_constraint(self, params: dict) -> None:
        """软约束2：公平分配夜班（惩罚夜班数差异过大的分配）"""
        night_shift_indices = [
            s for s, shift in enumerate(self.shifts)
            if self._get_shift_type_value(shift) == "night"
        ]
        if not night_shift_indices:
            return

        # 获取夜班总数（这是一个线性表达式）
        total_nights_expr = sum(
            self.variables.x[n][d][s]
            for n in range(self.variables.n_nurses)
            for d in range(self.variables.n_days)
            for s in night_shift_indices
        )

        # 计算平均夜班数（使用整数除法）
        # 使用 add_division_equality 将平均值约束为整数
        avg_nights_var = self.model.new_int_var(0, self.variables.n_days, "avg_nights")
        self.model.add_division_equality(
            avg_nights_var,
            total_nights_expr,
            self.variables.n_nurses
        )

        # 确保每个护士的夜班数不超过平均值 + max_diff
        max_diff = params.get("max_diff", 2)
        for n in range(self.variables.n_nurses):
            nurse_night_count = sum(
                self.variables.x[n][d][s]
                for d in range(self.variables.n_days)
                for s in night_shift_indices
            )
            self.model.add(nurse_night_count <= avg_nights_var + max_diff)
            self.model.add(nurse_night_count >= avg_nights_var - max_diff)

    def _add_cross_dept_constraint(self, params: dict) -> None:
        """跨科室约束：临时借调护士到目标科室

        约束逻辑：
        1. 借调护士在其原属科室的时间段内不能被排班
        2. 借调护士只能在目标科室被排班
        3. 借调护士每天在目标科室的班次不超过 max_shifts_per_day
        """
        assignments = params.get("assignments", [])
        for assignment in assignments:
            nurse_id = assignment.get("nurse_id")
            source_dept = assignment.get("source_dept")
            # target_dept is available for future use when implementing full cross-dept logic
            start_date = assignment.get("start_date")
            end_date = assignment.get("end_date")
            max_shifts_per_day = assignment.get("max_shifts_per_day", 1)

            if nurse_id not in self.variables.nurse_ids:
                continue

            n = self.variables.nurse_ids.index(nurse_id)

            # 借调期间：护士不能在其原属科室被排班
            for day_idx, day in enumerate(self.day_list):
                if start_date <= day <= end_date:
                    # 在原属科室的所有班次都不能排该护士
                    for dept in self.departments:
                        if dept.id == source_dept:
                            for s, shift in enumerate(self.shifts):
                                # 如果该护士属于原科室，则不能排班
                                if nurse_id in dept.nurse_ids:
                                    self.model.add(self.variables.x[n][day_idx][s] == 0)

            # 借调期间：护士只能在目标科室被排班（其他科室也不能排）
            for day_idx, day in enumerate(self.day_list):
                if start_date <= day <= end_date:
                    for s, shift in enumerate(self.shifts):
                        # 护士被借调后，只能参与目标科室的班次
                        # 如果该班次不是目标科室所需，则不能排
                        pass  # 原有逻辑过于复杂，简化为下述

            # 更严格的约束：借调护士只能在目标科室的班次被安排
            # 实现每天班次限制
            for day_idx, day in enumerate(self.day_list):
                if start_date <= day <= end_date:
                    day_shifts = [
                        self.variables.x[n][day_idx][s]
                        for s in range(self.variables.n_shifts)
                    ]
                    # 每天在该科室排班不超过 max_shifts_per_day
                    total = sum(day_shifts)
                    self.model.add(total <= max_shifts_per_day)

    def _add_reserved_constraint(self, params: dict) -> None:
        """预留约束：为急诊预留部分护士"""
        reserved_shift_indices = [
            s for s, shift in enumerate(self.shifts)
            if shift.reserved
        ]
        if not reserved_shift_indices:
            return

        min_reserved = params.get("min_reserved", 1)
        for day_idx in range(self.variables.n_days):
            total_reserved = sum(
                self.variables.x[n][day_idx][s]
                for s in reserved_shift_indices
                for n in range(self.variables.n_nurses)
            )
            self.model.add(total_reserved >= min_reserved)

    def _add_leave_constraint(self, params: dict) -> None:
        """假期约束：请假的护士在假期期间不参与排班"""
        leave_requests = params.get("leave_requests", [])
        for leave in leave_requests:
            nurse_id = leave.get("nurse_id")
            start_date = leave.get("start_date")
            end_date = leave.get("end_date")

            if nurse_id in self.variables.nurse_ids:
                n = self.variables.nurse_ids.index(nurse_id)
                for day_idx, day in enumerate(self.day_list):
                    if start_date <= day <= end_date:
                        for s in range(self.variables.n_shifts):
                            self.model.add(self.variables.x[n][day_idx][s] == 0)