"""Tests for API endpoints."""
import pytest
from fastapi.testclient import TestClient

from src.api.routes import app


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


def test_root_endpoint(client):
    """Test root endpoint."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "message" in data
    assert "version" in data


def test_health_endpoint(client):
    """Test health check endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "timestamp" in data


def test_solve_endpoint(client):
    """Test /solve endpoint with sample data."""
    request_data = {
        "config": {
            "nurses": [
                {
                    "id": "N001",
                    "name": "护士A",
                    "department": "内科",
                    "skills": ["基础护理"],
                    "max_shifts_per_week": 5,
                    "preferences": [],
                },
                {
                    "id": "N002",
                    "name": "护士B",
                    "department": "内科",
                    "skills": ["基础护理"],
                    "max_shifts_per_week": 5,
                    "preferences": [],
                },
            ],
            "shifts": [
                {
                    "id": "白班",
                    "name": "白班",
                    "start_time": "08:00",
                    "end_time": "16:00",
                    "required_count": 1,
                    "shift_type": "day",
                },
                {
                    "id": "夜班",
                    "name": "夜班",
                    "start_time": "20:00",
                    "end_time": "04:00",
                    "required_count": 1,
                    "shift_type": "night",
                },
            ],
            "departments": [],
            "constraints": [],
        },
        "days": ["2024-01-01", "2024-01-02"],
        "time_limit_seconds": 10,
        "num_workers": 2,
    }

    response = client.post("/solve", json=request_data)
    assert response.status_code == 200
    data = response.json()
    assert "schedule" in data
    assert "stats" in data
    assert "status" in data


def test_schedule_not_found(client):
    """Test /schedule/{date} returns 404 when not found."""
    response = client.get("/schedule/2099-12-31")
    assert response.status_code == 404


def test_nurse_schedule_not_found(client):
    """Test /nurse/{nurse_id}/schedule returns 404 when not found."""
    response = client.get("/nurse/N999/schedule")
    assert response.status_code == 404


def test_swap_endpoint(client):
    """Test /swap endpoint."""
    request_data = {
        "nurse_a": "N001",
        "nurse_b": "N002",
        "date": "2024-01-01",
        "shift_id": "白班",
    }

    response = client.post("/swap", json=request_data)
    assert response.status_code == 200
    data = response.json()
    assert "valid" in data
    assert "swap" in data


def test_history_endpoint(client):
    """Test /history endpoint."""
    response = client.get("/history?limit=5")
    assert response.status_code == 200
    data = response.json()
    assert "history" in data
    assert "count" in data