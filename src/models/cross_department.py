from datetime import datetime
from pydantic import BaseModel, Field, field_validator


class CrossDeptAssignment(BaseModel):
    """跨科室借调分配：护士临时借调到目标科室支援

    用于跨科室人员借调、联合排班等复杂场景。
    例如：内科护士小明临时借调到急诊科参与排班。
    """
    nurse_id: str = Field(..., description="被借调护士ID")
    source_dept: str = Field(..., description="护士原属科室")
    target_dept: str = Field(..., description="借调目标科室")
    start_date: str = Field(..., description="借调开始日期，格式 YYYY-MM-DD")
    end_date: str = Field(..., description="借调结束日期，格式 YYYY-MM-DD")
    max_shifts_per_day: int = Field(default=1, ge=1, description="借调期间每天最多班次数")

    @field_validator("start_date", "end_date")
    @classmethod
    def validate_date_format(cls, v: str) -> str:
        try:
            datetime.strptime(v, "%Y-%m-%d")
        except ValueError:
            raise ValueError(f"日期格式无效：{v}，应为 YYYY-MM-DD")
        return v

    def is_active_on(self, date: str) -> bool:
        """判断借调在指定日期是否生效"""
        return self.start_date <= date <= self.end_date


class CrossDeptBorrowingRule(BaseModel):
    """跨科室借调规则：定义科室之间能否互相借调"""
    source_dept: str = Field(..., description="源科室")
    target_dept: str = Field(..., description="目标科室")
    allowed: bool = Field(default=True, description="是否允许借调")
    min_experience_months: int = Field(default=0, description="借调护士最低工作月数")
    skills_required: list[str] = Field(default_factory=list, description="借调所需技能")


class CrossDeptPool(BaseModel):
    """跨科室共享护士池：可被多科室借调的护士集合"""
    pool_id: str = Field(..., description="共享池ID")
    pool_name: str = Field(..., description="共享池名称，如：机动护士队")
    nurse_ids: list[str] = Field(default_factory=list, description="共享池中的护士ID列表")
    departments: list[str] = Field(default_factory=list, description="可支援的科室列表")
    max_borrow_days_per_month: int = Field(default=10, description="每人每月最多被借调天数")
