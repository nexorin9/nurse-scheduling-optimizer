"""Swap model for nurse shift exchange."""
from pydantic import BaseModel, Field


class Swap(BaseModel):
    """Represents a shift swap between two nurses."""

    nurse_a: str = Field(..., description="护士A的ID")
    nurse_b: str = Field(..., description="护士B的ID")
    date: str = Field(..., description="调班日期，格式 YYYY-MM-DD")
    shift_id: str = Field(..., description="被交换的班次ID")

    model_config = {"use_enum_values": True}


class SwapValidationResult(BaseModel):
    """Result of swap validation."""

    valid: bool = Field(..., description="调班是否有效")
    conflicts: list[str] = Field(default_factory=list, description="冲突描述列表")
    warnings: list[str] = Field(default_factory=list, description="警告信息列表")