from enum import Enum
from pydantic import BaseModel, Field


class ShiftType(str, Enum):
    DAY = "day"
    NIGHT = "night"
    ON_CALL = "on_call"
    RESERVE = "reserve"


class Shift(BaseModel):
    id: str = Field(..., description="班次唯一标识")
    name: str = Field(..., description="班次名称，如：白班、夜班、值班")
    shift_type: ShiftType = Field(default=ShiftType.DAY, description="班次类型")
    start_time: str = Field(..., description="班次开始时间，格式 HH:MM")
    end_time: str = Field(..., description="班次结束时间，格式 HH:MM")
    required_count: int = Field(..., ge=1, description="该班次所需最少护士数")
    required_skills: list[str] = Field(default_factory=list, description="该班次必需的技能列表")
    reserved: bool = Field(default=False, description="是否为预留机动班次")

    model_config = {"use_enum_values": True}