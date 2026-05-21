"""Tests for the scheduler module."""
import pytest
from datetime import datetime, timedelta

from src.models import Nurse, Shift, Department, Constraint, ConstraintType
from src.solver.scheduler import Scheduler, SolveStats, solve_scheduling


@pytest.fixture
def simple_nurses():
    return [
        Nurse(id="N001", name="张三", department="内科", skills=[], max_shifts_per_week=5),
        Nurse(id="N002", name="李四", department="内科", skills=[], max_shifts_per_week=5),
        Nurse(id="N003", name="王五", department="外科", skills=[], max_shifts_per_week=5),
    ]


@pytest.fixture
def simple_shifts():
    return [
        Shift(id="S001", name="白班", shift_type="day", start_time="08:00", end_time="16:00", required_count=2),
        Shift(id="S002", name="夜班", shift_type="night", start_time="20:00", end_time="08:00", required_count=1),
    ]


@pytest.fixture
def simple_departments():
    return [
        Department(id="D001", name="内科", nurse_ids=["N001", "N002"], min_coverage=2),
        Department(id="D002", name="外科", nurse_ids=["N003"], min_coverage=1),
    ]


@pytest.fixture
def simple_constraints():
    return [
        Constraint(type=ConstraintType.MIN_COVERAGE, parameters={"min_count": 1}, hard=True),
        Constraint(type=ConstraintType.MAX_SHIFTS_PER_NURSE, parameters={"max_shifts": 3}, hard=True),
    ]


@pytest.fixture
def day_list():
    base = datetime(2026, 5, 25)
    return [(base + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(3)]


class TestScheduler:
    def test_scheduler_init(self, simple_nurses, simple_shifts, simple_departments, simple_constraints, day_list):
        """Test scheduler initialization."""
        scheduler = Scheduler(
            nurses=simple_nurses,
            shifts=simple_shifts,
            departments=simple_departments,
            constraints=simple_constraints,
            day_list=day_list,
        )
        assert scheduler.nurses == simple_nurses
        assert scheduler.shifts == simple_shifts
        assert scheduler.day_list == day_list
        assert scheduler.nurse_ids == ["N001", "N002", "N003"]
        assert scheduler.shift_ids == ["S001", "S002"]

    def test_solve_simple(self, simple_nurses, simple_shifts, simple_departments, simple_constraints, day_list):
        """Test solving a simple scheduling problem."""
        scheduler = Scheduler(
            nurses=simple_nurses,
            shifts=simple_shifts,
            departments=simple_departments,
            constraints=simple_constraints,
            day_list=day_list,
            time_limit_seconds=10,
            num_workers=1,
        )
        results, stats = scheduler.solve()

        assert isinstance(results, list)
        assert isinstance(stats, SolveStats)
        assert stats.status in ("optimal", "feasible", "unknown")

    def test_solve_with_all_covered(self, simple_nurses, simple_shifts, simple_departments, simple_constraints, day_list):
        """Test that all shifts are covered after solving."""
        scheduler = Scheduler(
            nurses=simple_nurses,
            shifts=simple_shifts,
            departments=simple_departments,
            constraints=simple_constraints,
            day_list=day_list,
            time_limit_seconds=10,
            num_workers=1,
        )
        results, stats = scheduler.solve()

        shift_assignments = {(r.date, r.shift_id) for r in results}
        for day in day_list:
            for shift in simple_shifts:
                assert (day, shift.id) in shift_assignments or stats.status == "infeasible"

    def test_solve_respects_max_shifts(self, simple_nurses, simple_shifts, simple_departments, simple_constraints, day_list):
        """Test that max shifts constraint is respected."""
        scheduler = Scheduler(
            nurses=simple_nurses,
            shifts=simple_shifts,
            departments=simple_departments,
            constraints=simple_constraints,
            day_list=day_list,
            time_limit_seconds=10,
            num_workers=1,
        )
        results, stats = scheduler.solve()

        nurse_shift_counts = {}
        for r in results:
            nurse_shift_counts[r.nurse_id] = nurse_shift_counts.get(r.nurse_id, 0) + 1

        for nurse_id, count in nurse_shift_counts.items():
            assert count <= 3

    def test_solve_stats(self, simple_nurses, simple_shifts, simple_departments, simple_constraints, day_list):
        """Test that solve stats are populated."""
        scheduler = Scheduler(
            nurses=simple_nurses,
            shifts=simple_shifts,
            departments=simple_departments,
            constraints=simple_constraints,
            day_list=day_list,
            time_limit_seconds=10,
            num_workers=1,
        )
        results, stats = scheduler.solve()

        assert stats.solve_time_seconds >= 0
        assert stats.num_variables > 0
        assert stats.num_constraints > 0
        assert stats.status != "unknown" or stats.num_solutions > 0

    def test_solve_solves_in_reasonable_time(self, simple_nurses, simple_shifts, simple_departments, simple_constraints, day_list):
        """Test that small scale problem solves quickly."""
        scheduler = Scheduler(
            nurses=simple_nurses,
            shifts=simple_shifts,
            departments=simple_departments,
            constraints=simple_constraints,
            day_list=day_list,
            time_limit_seconds=10,
            num_workers=1,
        )
        results, stats = scheduler.solve()

        assert stats.solve_time_seconds < 10


class TestSolveStats:
    def test_solve_stats_init(self):
        """Test SolveStats initialization."""
        stats = SolveStats()
        assert stats.solve_time_seconds == 0.0
        assert stats.num_variables == 0
        assert stats.num_constraints == 0
        assert stats.objective_value == 0.0
        assert stats.status == "unknown"
        assert stats.num_solutions == 0


class TestSolveSchedulingFunction:
    def test_solve_scheduling_convenience_function(self, simple_nurses, simple_shifts, simple_departments, simple_constraints, day_list):
        """Test the convenience function."""
        results, stats = solve_scheduling(
            nurses=simple_nurses,
            shifts=simple_shifts,
            departments=simple_departments,
            constraints=simple_constraints,
            day_list=day_list,
            time_limit_seconds=10,
            num_workers=1,
        )

        assert isinstance(results, list)
        assert isinstance(stats, SolveStats)