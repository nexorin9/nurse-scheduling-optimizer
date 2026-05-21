"""Configuration loader for nurse scheduling optimizer."""
import json
from pathlib import Path
from typing import Any

import yaml

from src.models.constraint import Constraint, ConstraintType
from src.models.department import Department
from src.models.nurse import Nurse
from src.models.shift import Shift


class ConfigValidationError(Exception):
    """Configuration validation error."""


class ConfigLoader:
    """Load and validate configuration from YAML/JSON files."""

    def __init__(self, config_path: str | Path | None = None):
        self.config_path = Path(config_path) if config_path else None
        self._nurses: list[Nurse] = []
        self._shifts: list[Shift] = []
        self._departments: list[Department] = []
        self._constraints: list[Constraint] = []

    def load_nurses(self, path: str | Path | None = None) -> list[Nurse]:
        """Load nurses from JSON or YAML file."""
        file_path = self._resolve_path(path, "nurses")
        data = self._load_file(file_path)

        nurses = []
        for item in data if isinstance(data, list) else data.get("nurses", []):
            nurses.append(Nurse(**item))
        self._nurses = nurses
        return nurses

    def load_shifts(self, path: str | Path | None = None) -> list[Shift]:
        """Load shifts from JSON or YAML file."""
        file_path = self._resolve_path(path, "shifts")
        data = self._load_file(file_path)

        shifts = []
        for item in data if isinstance(data, list) else data.get("shifts", []):
            shifts.append(Shift(**item))
        self._shifts = shifts
        return shifts

    def load_departments(self, path: str | Path | None = None) -> list[Department]:
        """Load departments from JSON or YAML file."""
        file_path = self._resolve_path(path, "departments")
        data = self._load_file(file_path)

        departments = []
        for item in data if isinstance(data, list) else data.get("departments", []):
            departments.append(Department(**item))
        self._departments = departments
        return departments

    def load_constraints(self, path: str | Path | None = None) -> list[Constraint]:
        """Load constraints from JSON or YAML file."""
        file_path = self._resolve_path(path, "constraints")
        data = self._load_file(file_path)

        constraints = []
        for item in data if isinstance(data, list) else data.get("constraints", []):
            constraint_type = item.get("type")
            if isinstance(constraint_type, str):
                item["type"] = ConstraintType(item["type"])
            constraints.append(Constraint(**item))
        self._constraints = constraints
        return constraints

    def load_all(self, config_path: str | Path | None = None) -> dict[str, Any]:
        """Load all configuration components."""
        if config_path:
            self.config_path = Path(config_path)

        if not self.config_path:
            raise ConfigValidationError("No config path provided")

        data = self._load_file(self.config_path)

        if not isinstance(data, dict):
            raise ConfigValidationError("Config must be a dictionary")

        self._validate_required_fields(data)

        nurses_data = data.get("nurses")
        shifts_data = data.get("shifts")
        departments_data = data.get("departments")
        constraints_data = data.get("constraints")

        if isinstance(nurses_data, list):
            self._nurses = [Nurse(**n) for n in nurses_data]
        else:
            self._nurses = self.load_nurses(data.get("nurses_file"))

        if isinstance(shifts_data, list):
            self._shifts = [Shift(**s) for s in shifts_data]
        else:
            self._shifts = self.load_shifts(data.get("shifts_file"))

        if isinstance(departments_data, list):
            self._departments = [Department(**d) for d in departments_data]
        else:
            self._departments = self.load_departments(data.get("departments_file"))

        if isinstance(constraints_data, list):
            constraints = []
            for item in constraints_data:
                constraint_type = item.get("type")
                if isinstance(constraint_type, str):
                    item["type"] = ConstraintType(item["type"])
                constraints.append(Constraint(**item))
            self._constraints = constraints
        else:
            self._constraints = self.load_constraints(data.get("constraints_file"))

        return {
            "nurses": self._nurses,
            "shifts": self._shifts,
            "departments": self._departments,
            "constraints": self._constraints,
            "objectives": data.get("objectives"),
        }

    def _resolve_path(
        self, path: str | Path | None, default_name: str
    ) -> Path | None:
        """Resolve file path from provided path or config directory."""
        if path:
            p = Path(path)
            if p.is_absolute():
                return p
            if self.config_path and self.config_path.is_file():
                return self.config_path.parent / p
            if self.config_path and self.config_path.is_dir():
                return self.config_path / p
            return p
        if self.config_path and self.config_path.is_file():
            return self.config_path.parent / f"{default_name}.yaml"
        if self.config_path and self.config_path.is_dir():
            return self.config_path / f"{default_name}.yaml"
        return None

    def _load_file(self, path: Path | None) -> Any:
        """Load and parse YAML or JSON file."""
        if not path or not path.exists():
            return [] if not path else []

        content = path.read_text(encoding="utf-8")

        if path.suffix in (".yaml", ".yml"):
            return yaml.safe_load(content) or []
        elif path.suffix == ".json":
            return json.loads(content)
        else:
            with open(path, encoding="utf-8") as f:
                try:
                    return yaml.safe_load(f) or []
                except yaml.YAMLError:
                    f.seek(0)
                    return json.load(f)

    def _validate_required_fields(self, data: dict[str, Any]) -> None:
        """Validate required configuration fields."""
        has_nurses = "nurses" in data or "nurses_file" in data
        has_shifts = "shifts" in data or "shifts_file" in data
        missing = []
        if not has_nurses:
            missing.append("nurses")
        if not has_shifts:
            missing.append("shifts")
        if missing:
            raise ConfigValidationError(f"Missing required fields: {', '.join(missing)}")


def load_config(config_path: str | Path) -> dict[str, Any]:
    """Convenience function to load configuration."""
    loader = ConfigLoader(config_path)
    return loader.load_all()