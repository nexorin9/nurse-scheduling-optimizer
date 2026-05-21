from pydantic import BaseModel, Field


class Department(BaseModel):
    id: str = Field(..., description="科室唯一标识")
    name: str = Field(..., description="科室名称")
    nurse_ids: list[str] = Field(default_factory=list, description="本科室护士ID列表")
    min_coverage: int = Field(default=1, ge=1, description="最低覆盖人数要求")