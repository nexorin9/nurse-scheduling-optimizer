"""急诊预留机制：为急诊预留部分护士作为机动人员，在出现突发情况时可快速补位。"""
from dataclasses import dataclass
from typing import Optional

from src.models import Nurse, ScheduleResult


@dataclass
class ReservedNurseActivation:
    """预留护士激活记录"""
    nurse_id: str
    date: str
    shift_id: str
    original_nurse_id: Optional[str] = None
    reason: str = ""


class ReservedNurseManager:
    """预留护士管理器：管理预留护士的激活和调度"""

    def __init__(self, nurses: list[Nurse], reserved_shift_ids: list[str]):
        self.nurses = {n.id: n for n in nurses}
        self.reserved_shift_ids = set(reserved_shift_ids)
        self._activated_reserved: list[ReservedNurseActivation] = []

    def get_reserved_nurses(self) -> list[Nurse]:
        """获取所有预留护士（用于急诊的机动人员）"""
        return [n for n in self.nurses.values() if n.skills and "急诊" in n.skills]

    def get_available_reserved_nurse(
        self,
        date: str,
        shift_id: str,
        already_assigned: list[str],
    ) -> Optional[Nurse]:
        """
        获取可用的预留护士。

        Args:
            date: 日期
            shift_id: 班次ID
            already_assigned: 该日期班次已分配的护士ID列表

        Returns:
            可用的预留护士，如果没有可用则返回None
        """
        if shift_id not in self.reserved_shift_ids:
            return None

        for nurse in self.get_reserved_nurses():
            if nurse.id not in already_assigned:
                if not nurse.exempted:
                    return nurse
        return None

    def activate_reserved(
        self,
        date: str,
        shift_id: str,
        original_nurse_id: Optional[str] = None,
        reason: str = "突发情况需要补充人手",
    ) -> ReservedNurseActivation:
        """
        激活预留护士机制。

        当急诊出现突发情况时，将预留护士激活补位。

        Args:
            date: 日期
            shift_id: 班次ID
            original_nurse_id: 被替换的原始护士ID（如果有）
            reason: 激活原因

        Returns:
            激活记录
        """
        activation = ReservedNurseActivation(
            nurse_id="",  # Will be set when a reserved nurse is assigned
            date=date,
            shift_id=shift_id,
            original_nurse_id=original_nurse_id,
            reason=reason,
        )
        self._activated_reserved.append(activation)
        return activation

    def replace_with_reserved(
        self,
        schedule_results: list[ScheduleResult],
        date: str,
        shift_id: str,
        reason: str = "紧急补充",
    ) -> tuple[list[ScheduleResult], ReservedNurseActivation | None]:
        """
        用预留护士替换排班结果中的某个班次。

        Args:
            schedule_results: 当前排班结果
            date: 日期
            shift_id: 班次ID
            reason: 替换原因

        Returns:
            (更新后的排班结果, 激活记录)
        """
        if shift_id not in self.reserved_shift_ids:
            return schedule_results, None

        # 找出当前班次已分配的护士
        assigned_nurse_ids = [
            r.nurse_id for r in schedule_results
            if r.date == date and r.shift_id == shift_id
        ]

        # 获取可用预留护士
        reserved_nurse = self.get_available_reserved_nurse(date, shift_id, assigned_nurse_ids)

        if reserved_nurse is None:
            return schedule_results, None

        # 激活预留护士
        activation = self.activate_reserved(
            date=date,
            shift_id=shift_id,
            original_nurse_id=assigned_nurse_ids[0] if assigned_nurse_ids else None,
            reason=reason,
        )

        # 更新激活记录中的护士ID
        activation.nurse_id = reserved_nurse.id

        # 更新排班结果
        new_results = []
        replaced = False
        for r in schedule_results:
            if r.date == date and r.shift_id == shift_id and not replaced:
                # 替换为预留护士
                new_results.append(
                    ScheduleResult(
                        date=date,
                        shift_id=shift_id,
                        nurse_id=reserved_nurse.id,
                        covered=True,
                    )
                )
                replaced = True
            else:
                new_results.append(r)

        return new_results, activation

    def get_activated_reserved_count(self, date: str | None = None) -> int:
        """获取已激活的预留护士数量"""
        if date is None:
            return len(self._activated_reserved)
        return sum(1 for a in self._activated_reserved if a.date == date)

    def get_activations(self) -> list[ReservedNurseActivation]:
        """获取所有激活记录"""
        return self._activated_reserved.copy()


def check_reserved_coverage(
    schedule_results: list[ScheduleResult],
    reserved_shift_ids: list[str],
    min_reserved_per_day: int,
) -> dict[str, int]:
    """
    检查每天的预留覆盖情况。

    Args:
        schedule_results: 排班结果
        reserved_shift_ids: 预留班次ID列表
        min_reserved_per_day: 每天最少预留人数

    Returns:
        每天预留覆盖数量的字典
    """
    coverage: dict[str, int] = {}
    reserved_shift_set = set(reserved_shift_ids)

    for result in schedule_results:
        if result.shift_id in reserved_shift_set:
            if result.date not in coverage:
                coverage[result.date] = 0
            coverage[result.date] += 1

    return coverage


def validate_reserved_shift_requirements(
    schedule_results: list[ScheduleResult],
    shifts: list,
    min_reserved: int = 1,
    day_list: list[str] | None = None,
) -> tuple[bool, list[str]]:
    """
    验证预留班次是否满足最低要求。

    Args:
        schedule_results: 排班结果
        shifts: 班次列表
        min_reserved: 每天最少预留人数
        day_list: 所有需要检查的日期列表（如果为None，则只检查有预约的日期）

    Returns:
        (是否满足要求, 违反要求的日期列表)
    """
    reserved_shift_ids = [s.id for s in shifts if getattr(s, 'reserved', False)]

    if not reserved_shift_ids:
        return True, []

    coverage = check_reserved_coverage(schedule_results, reserved_shift_ids, min_reserved)

    violations = []

    # 如果提供了day_list，检查所有日期
    if day_list is not None:
        for date in day_list:
            count = coverage.get(date, 0)
            if count < min_reserved:
                violations.append(f"{date}: 预留{count}人 < 要求{min_reserved}人")
    else:
        # 否则只检查有预约的日期
        for date, count in coverage.items():
            if count < min_reserved:
                violations.append(f"{date}: 预留{count}人 < 要求{min_reserved}人")

    return len(violations) == 0, violations