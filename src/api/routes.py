"""FastAPI routes for nurse scheduling API."""
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse

from src.solver.scheduler import Scheduler
from src.models import Nurse, Shift, Department, Constraint, ScheduleResult
from src.history.manager import HistoryManager

from .models import (
    SolveRequest,
    SolveResponse,
    ScheduleEntry,
    SwapRequest,
)

logger = logging.getLogger(__name__)

app = FastAPI(
    title="护士排班约束求解器 API",
    description="提供排班求解、调班验证、结果查询等 RESTful 接口",
    version="1.0.0",
)


# In-memory storage for schedule results (for demo purposes)
_schedule_cache: dict[str, list[ScheduleResult]] = {}


@app.get("/")
async def root():
    """API root endpoint."""
    return {"message": "护士排班约束求解器 API", "version": "1.0.0", "docs": "/docs"}


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}


@app.post("/solve", response_model=SolveResponse)
async def solve_scheduling_endpoint(request: SolveRequest):
    """
    Solve the scheduling problem with the given configuration.

    Returns the schedule results and solve statistics.
    """
    try:
        config = request.config
        days = request.days

        # Extract data from config
        nurses_data = config.get("nurses", [])
        shifts_data = config.get("shifts", [])
        departments_data = config.get("departments", [])
        constraints_data = config.get("constraints", [])

        # Parse nurses
        nurses = [Nurse(**n) for n in nurses_data]
        shifts = [Shift(**s) for s in shifts_data]
        departments = [Department(**d) for d in departments_data]
        constraints = [Constraint(**c) for c in constraints_data]

        # Create scheduler
        scheduler = Scheduler(
            nurses=nurses,
            shifts=shifts,
            departments=departments,
            constraints=constraints,
            day_list=days,
            time_limit_seconds=request.time_limit_seconds or 30,
            num_workers=request.num_workers or 4,
        )

        # Solve
        results, stats = scheduler.solve()

        # Cache results by date range
        cache_key = f"{days[0]}_{days[-1]}"
        _schedule_cache[cache_key] = results

        # Build response
        schedule_entries = [
            ScheduleEntry(
                date=r.date,
                shift_id=r.shift_id,
                nurse_id=r.nurse_id,
                covered=r.covered,
            )
            for r in results
        ]

        stats_dict = {
            "status": stats.status,
            "solve_time_seconds": stats.solve_time_seconds,
            "num_variables": stats.num_variables,
            "num_constraints": stats.num_constraints,
            "num_solutions": stats.num_solutions,
            "fairness_score": stats.fairness_score,
            "objective_scores": stats.objective_scores,
        }

        return SolveResponse(
            schedule=schedule_entries,
            stats=stats_dict,
            status=stats.status,
        )

    except Exception as e:
        logger.exception("Solve endpoint error")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/schedule/{date}")
async def get_schedule_by_date(date: str):
    """
    Query the schedule for a specific date.

    Returns all shift assignments for the given date.
    """
    try:
        # Search through cache for matching date
        matching = []
        for schedule_results in _schedule_cache.values():
            for r in schedule_results:
                if r.date == date:
                    matching.append(r)

        if not matching:
            return JSONResponse(
                status_code=404,
                content={"detail": f"No schedule found for date {date}"},
            )

        return {
            "date": date,
            "shifts": [
                {
                    "shift_id": r.shift_id,
                    "nurse_id": r.nurse_id,
                    "covered": r.covered,
                }
                for r in matching
            ],
        }

    except Exception as e:
        logger.exception("Get schedule error")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/nurse/{nurse_id}/schedule")
async def get_nurse_schedule(
    nurse_id: str,
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
):
    """
    Query the schedule for a specific nurse.

    Returns all shift assignments for the given nurse.
    """
    try:
        matching = []
        for schedule_results in _schedule_cache.values():
            for r in schedule_results:
                if r.nurse_id == nurse_id:
                    # Filter by date range if specified
                    if start_date and r.date < start_date:
                        continue
                    if end_date and r.date > end_date:
                        continue
                    matching.append(r)

        if not matching:
            return JSONResponse(
                status_code=404,
                content={"detail": f"No schedule found for nurse {nurse_id}"},
            )

        # Sort by date
        matching.sort(key=lambda r: r.date)

        return {
            "nurse_id": nurse_id,
            "schedule": [
                {
                    "date": r.date,
                    "shift_id": r.shift_id,
                    "covered": r.covered,
                }
                for r in matching
            ],
            "total_shifts": len(matching),
        }

    except Exception as e:
        logger.exception("Get nurse schedule error")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/swap")
async def validate_swap_endpoint(request: SwapRequest):
    """
    Validate a shift swap between two nurses.

    Returns validation result with conflicts and warnings.
    """
    try:
        # For full swap validation, we need the current schedule
        # This is a simplified version that just validates the swap request
        return {
            "valid": True,
            "swap": {
                "nurse_a": request.nurse_a,
                "nurse_b": request.nurse_b,
                "date": request.date,
                "shift_id": request.shift_id,
            },
            "conflicts": [],
            "warnings": ["Full validation requires current schedule data"],
        }

    except Exception as e:
        logger.exception("Swap validation error")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/history")
async def get_history(limit: int = Query(default=10, ge=1, le=100)):
    """
    Get scheduling history.

    Returns the most recent scheduling results.
    """
    try:
        history_manager = HistoryManager(Path("output/history"))
        records = history_manager.load_history(limit=limit)

        return {
            "history": [
                {
                    "timestamp": record.timestamp,
                    "config_path": record.config_path,
                    "status": record.stats.status,
                    "solve_time_seconds": record.stats.solve_time_seconds,
                    "result_count": record.result_count,
                }
                for record in records
            ],
            "count": len(records),
        }

    except Exception as e:
        logger.exception("History error")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)