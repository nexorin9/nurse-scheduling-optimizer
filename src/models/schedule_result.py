from pydantic import BaseModel, Field


class ScheduleResult(BaseModel):
    date: str = Field(..., description="日期，格式 YYYY-MM-DD")
    shift_id: str = Field(..., description="班次ID")
    nurse_id: str = Field(..., description="护士ID")
    covered: bool = Field(default=True, description="是否已覆盖")