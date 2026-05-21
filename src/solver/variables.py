from ortools.sat.python.cp_model import IntVar


class SchedulingVariables:
    """调度变量：x[nurse][day][shift] 表示护士nurse在day天是否被安排到shift班次"""

    def __init__(
        self,
        model,
        nurse_ids: list[str],
        day_list: list[str],
        shift_ids: list[str],
    ):
        self.model = model
        self.nurse_ids = nurse_ids
        self.day_list = day_list
        self.shift_ids = shift_ids
        self.n_nurses = len(nurse_ids)
        self.n_days = len(day_list)
        self.n_shifts = len(shift_ids)

        self.x: list[list[list[IntVar]]] = []
        self._create_variables()

    def _create_variables(self) -> None:
        """创建三维决策变量 x[nurse][day][shift]"""
        self.x = []
        for n in range(self.n_nurses):
            day_vars: list[list[IntVar]] = []
            for d in range(self.n_days):
                shift_vars: list[IntVar] = []
                for s in range(self.n_shifts):
                    var = self.model.new_int_var(0, 1, f"x_{n}_{d}_{s}")
                    shift_vars.append(var)
                day_vars.append(shift_vars)
            self.x.append(day_vars)

    def get_var(self, nurse_idx: int, day_idx: int, shift_idx: int) -> IntVar:
        """获取变量 x[nurse_idx][day_idx][shift_idx]"""
        return self.x[nurse_idx][day_idx][shift_idx]

    def nurse_shift_var(self, nurse_id: str, day: str, shift_id: str) -> IntVar:
        """通过ID获取变量"""
        nurse_idx = self.nurse_ids.index(nurse_id)
        day_idx = self.day_list.index(day)
        shift_idx = self.shift_ids.index(shift_id)
        return self.get_var(nurse_idx, day_idx, shift_idx)