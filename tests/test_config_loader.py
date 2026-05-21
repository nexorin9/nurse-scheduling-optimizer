"""Tests for ConfigLoader."""
import json
import tempfile
from pathlib import Path

import pytest
import yaml

from src.config.loader import (
    ConfigLoader,
    ConfigValidationError,
    load_config,
)
from src.models.constraint import ConstraintType
from src.models.shift import ShiftType


class TestConfigLoader:
    """Test ConfigLoader class."""

    @pytest.fixture
    def temp_config_dir(self):
        """Create a temporary directory with sample config files."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield Path(tmpdir)

    @pytest.fixture
    def sample_nurses_yaml(self, temp_config_dir):
        """Create sample nurses YAML file."""
        nurses = [
            {"id": "N001", "name": "张三", "department": "内科", "skills": ["急诊"]},
            {"id": "N002", "name": "李四", "department": "内科", "skills": ["心内"]},
        ]
        path = temp_config_dir / "nurses.yaml"
        path.write_text(yaml.dump(nurses), encoding="utf-8")
        return path

    @pytest.fixture
    def sample_shifts_yaml(self, temp_config_dir):
        """Create sample shifts YAML file."""
        shifts = [
            {
                "id": "S001",
                "name": "白班",
                "shift_type": "day",
                "start_time": "08:00",
                "end_time": "16:00",
                "required_count": 2,
            },
            {
                "id": "S002",
                "name": "夜班",
                "shift_type": "night",
                "start_time": "20:00",
                "end_time": "08:00",
                "required_count": 2,
            },
        ]
        path = temp_config_dir / "shifts.yaml"
        path.write_text(yaml.dump(shifts), encoding="utf-8")
        return path

    @pytest.fixture
    def sample_departments_yaml(self, temp_config_dir):
        """Create sample departments YAML file."""
        departments = [
            {"id": "D001", "name": "内科", "nurse_ids": ["N001", "N002"], "min_coverage": 2},
        ]
        path = temp_config_dir / "departments.yaml"
        path.write_text(yaml.dump(departments), encoding="utf-8")
        return path

    @pytest.fixture
    def sample_constraints_yaml(self, temp_config_dir):
        """Create sample constraints YAML file."""
        constraints = [
            {"type": "min_coverage", "hard": True, "parameters": {"min_count": 2}},
            {
                "type": "fair_night_distribution",
                "hard": False,
                "parameters": {"weight": 1.0},
            },
        ]
        path = temp_config_dir / "constraints.yaml"
        path.write_text(yaml.dump(constraints), encoding="utf-8")
        return path

    def test_load_nurses_from_yaml(self, sample_nurses_yaml):
        """Test loading nurses from YAML file."""
        loader = ConfigLoader()
        nurses = loader.load_nurses(sample_nurses_yaml)

        assert len(nurses) == 2
        assert nurses[0].id == "N001"
        assert nurses[0].name == "张三"
        assert nurses[1].skills == ["心内"]

    def test_load_shifts_from_yaml(self, sample_shifts_yaml):
        """Test loading shifts from YAML file."""
        loader = ConfigLoader()
        shifts = loader.load_shifts(sample_shifts_yaml)

        assert len(shifts) == 2
        assert shifts[0].shift_type == ShiftType.DAY
        assert shifts[1].shift_type == ShiftType.NIGHT
        assert shifts[0].required_count == 2

    def test_load_departments_from_yaml(self, sample_departments_yaml):
        """Test loading departments from YAML file."""
        loader = ConfigLoader()
        departments = loader.load_departments(sample_departments_yaml)

        assert len(departments) == 1
        assert departments[0].name == "内科"
        assert len(departments[0].nurse_ids) == 2

    def test_load_constraints_from_yaml(self, sample_constraints_yaml):
        """Test loading constraints from YAML file."""
        loader = ConfigLoader()
        constraints = loader.load_constraints(sample_constraints_yaml)

        assert len(constraints) == 2
        assert constraints[0].type == ConstraintType.MIN_COVERAGE
        assert constraints[0].hard is True
        assert constraints[1].type == ConstraintType.FAIR_NIGHT_DISTRIBUTION
        assert constraints[1].hard is False

    def test_load_all_with_file_references(
        self,
        temp_config_dir,
        sample_nurses_yaml,
        sample_shifts_yaml,
        sample_departments_yaml,
        sample_constraints_yaml,
    ):
        """Test loading all config with file references."""
        config_data = {
            "nurses_file": sample_nurses_yaml.name,
            "shifts_file": sample_shifts_yaml.name,
            "departments_file": sample_departments_yaml.name,
            "constraints_file": sample_constraints_yaml.name,
        }

        config_path = temp_config_dir / "config.yaml"
        config_path.write_text(yaml.dump(config_data), encoding="utf-8")

        loader = ConfigLoader(temp_config_dir)
        result = loader.load_all(config_path)

        assert "nurses" in result
        assert "shifts" in result
        assert "departments" in result
        assert "constraints" in result
        assert len(result["nurses"]) == 2
        assert len(result["shifts"]) == 2

    def test_load_config_convenience_function(self, temp_config_dir):
        """Test load_config convenience function."""
        nurses = [
            {"id": "N001", "name": "张三", "department": "内科"},
        ]
        shifts = [
            {
                "id": "S001",
                "name": "白班",
                "shift_type": "day",
                "start_time": "08:00",
                "end_time": "16:00",
                "required_count": 1,
            },
        ]

        data = {"nurses": nurses, "shifts": shifts}
        config_path = temp_config_dir / "config.yaml"
        config_path.write_text(yaml.dump(data), encoding="utf-8")

        result = load_config(config_path)
        assert len(result["nurses"]) == 1
        assert len(result["shifts"]) == 1

    def test_validation_error_missing_fields(self, temp_config_dir):
        """Test validation error for missing required fields."""
        data = {"shifts": []}
        config_path = temp_config_dir / "config.yaml"
        config_path.write_text(yaml.dump(data), encoding="utf-8")

        loader = ConfigLoader()
        with pytest.raises(ConfigValidationError) as exc_info:
            loader.load_all(config_path)
        assert "nurses" in str(exc_info.value)

    def test_load_nurses_from_json(self, temp_config_dir):
        """Test loading nurses from JSON file."""
        nurses = [
            {"id": "N001", "name": "张三", "department": "内科"},
        ]
        path = temp_config_dir / "nurses.json"
        path.write_text(json.dumps(nurses), encoding="utf-8")

        loader = ConfigLoader()
        result = loader.load_nurses(path)
        assert len(result) == 1
        assert result[0].id == "N001"