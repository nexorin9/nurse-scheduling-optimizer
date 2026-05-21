"""Pydantic models for API request/response."""
from typing import Optional

from pydantic import BaseModel, Field


class SolveRequest(BaseModel):
    """Request body for /solve endpoint."""

    config: dict = Field(..., description="Configuration object")
    days: list[str] = Field(..., description="List of dates to schedule")
    time_limit_seconds: Optional[int] = Field(default=30, description="Solve timeout in seconds")
    num_workers: Optional[int] = Field(default=4, description="Number of parallel workers")


class ScheduleEntry(BaseModel):
    """Single schedule entry."""

    date: str
    shift_id: str
    nurse_id: str
    covered: bool = True


class SolveResponse(BaseModel):
    """Response from /solve endpoint."""

    schedule: list[ScheduleEntry]
    stats: dict
    status: str


class NurseScheduleQuery(BaseModel):
    """Query parameters for nurse schedule."""

    start_date: Optional[str] = None
    end_date: Optional[str] = None


class SwapRequest(BaseModel):
    """Request body for /swap endpoint."""

    nurse_a: str = Field(..., description="Nurse A ID")
    nurse_b: str = Field(..., description="Nurse B ID")
    date: str = Field(..., description="Swap date (YYYY-MM-DD)")
    shift_id: str = Field(..., description="Shift ID")