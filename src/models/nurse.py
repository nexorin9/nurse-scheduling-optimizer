from pydantic import BaseModel, Field


class Preference(BaseModel):
    date: str = Field(..., description="偏好日期，格式 YYYY-MM-DD")
    shift_id: str = Field(..., description="偏好的班次ID")
    weight: float = Field(default=1.0, ge=0.0, description="偏好权重，越高越优先满足")


class Nurse(BaseModel):
    id: str = Field(..., description="护士唯一标识")
    name: str = Field(..., description="护士姓名")
    department: str = Field(..., description="所属科室")
    skills: list[str] = Field(default_factory=list, description="护士技能列表")
    max_shifts_per_week: int = Field(default=5, ge=0, description="每周最大班次数")
    preferences: list[Preference] = Field(default_factory=list, description="班次偏好列表")
    exempted: bool = Field(default=False, description="是否豁免排班（如产假、病假）")

    model_config = {"use_enum_values": True}