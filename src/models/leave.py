from enum import Enum
from pydantic import BaseModel, Field


class LeaveType(str, Enum):
    """假期类型枚举"""
    ANNUAL = "annual"       # 年假
    SICK = "sick"          # 病假
    MATERNITY = "maternity" # 产假
    PERSONAL = "personal"   # 事假
    UNPAID = "unpaid"       # 无薪假


class Leave(BaseModel):
    """假期申请模型"""
    nurse_id: str = Field(..., description="护士ID")
    start_date: str = Field(..., description="假期开始日期，格式 YYYY-MM-DD")
    end_date: str = Field(..., description="假期结束日期，格式 YYYY-MM-DD")
    leave_type: LeaveType = Field(..., description="假期类型")
    reason: str = Field(default="", description="请假原因（可选）")

    model_config = {"use_enum_values": True}

    def is_on_leave(self, date: str) -> bool:
        """判断指定日期是否在假期内"""
        return self.start_date <= date <= self.end_date


class LeaveRequest(BaseModel):
    """假期请求集合（用于配置加载）"""
    leaves: list[Leave] = Field(default_factory=list, description="假期列表")

    def get_leaves_for_nurse(self, nurse_id: str) -> list[Leave]:
        """获取指定护士的所有假期申请"""
        return [leave for leave in self.leaves if leave.nurse_id == nurse_id]

    def get_nurses_on_leave(self, date: str) -> set[str]:
        """获取指定日期所有在休假的护士ID"""
        return {
            leave.nurse_id
            for leave in self.leaves
            if leave.is_on_leave(date)
        }
