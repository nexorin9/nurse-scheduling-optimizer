"""History manager for scheduling solve records."""
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from src.models.solve_record import (
    SolveRecord,
    HistoryCompareResult,
)

logger = logging.getLogger(__name__)

DEFAULT_HISTORY_DIR = Path("output/history")
MAX_HISTORY_FILES = 100


class HistoryManager:
    """Manages scheduling history records."""

    def __init__(self, history_dir: Optional[Path] = None):
        self.history_dir = history_dir or DEFAULT_HISTORY_DIR
        self.history_dir.mkdir(parents=True, exist_ok=True)

    def _get_record_filename(self, timestamp: str) -> Path:
        """Generate filename for a record based on timestamp."""
        safe_ts = timestamp.replace(":", "-").replace(".", "-")
        return self.history_dir / f"solve_record_{safe_ts}.json"

    def save_record(self, record: SolveRecord) -> Path:
        """Save a solve record to disk."""
        filename = self._get_record_filename(record.timestamp)
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(record.model_dump(), f, ensure_ascii=False, indent=2)
        logger.info(f"Saved solve record to {filename}")

        # Clean up old records if needed
        self._cleanup_old_records()

        return filename

    def load_record(self, filepath: Path) -> SolveRecord:
        """Load a solve record from disk."""
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        return SolveRecord(**data)

    def load_history(
        self,
        limit: Optional[int] = None,
        since: Optional[datetime] = None,
    ) -> list[SolveRecord]:
        """
        Load history records, optionally filtered.

        Args:
            limit: Maximum number of records to return (most recent first)
            since: Only return records after this datetime

        Returns:
            List of SolveRecord objects, sorted by timestamp (newest first)
        """
        if not self.history_dir.exists():
            return []

        records = []
        # Sort by timestamp in the JSON content, not file mtime
        files = list(self.history_dir.glob("solve_record_*.json"))

        def get_timestamp(p: Path) -> str:
            try:
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                return data.get("timestamp", "")
            except Exception:
                return ""

        for filepath in sorted(files, key=get_timestamp, reverse=True):
            try:
                record = self.load_record(filepath)
                if since and datetime.fromisoformat(record.timestamp) < since:
                    continue
                records.append(record)
                if limit and len(records) >= limit:
                    break
            except Exception as e:
                logger.warning(f"Failed to load record {filepath}: {e}")
                continue

        return records

    def get_latest(self) -> Optional[SolveRecord]:
        """Get the most recent solve record, or None if no records exist."""
        records = self.load_history(limit=1)
        return records[0] if records else None

    def compare(self, record_a: SolveRecord, record_b: SolveRecord) -> HistoryCompareResult:
        """
        Compare two solve records.

        Args:
            record_a: First record (older)
            record_b: Second record (newer)

        Returns:
            HistoryCompareResult with comparison metrics
        """
        ts_a = datetime.fromisoformat(record_a.timestamp)
        ts_b = datetime.fromisoformat(record_b.timestamp)
        time_diff = (ts_b - ts_a).total_seconds()

        return HistoryCompareResult(
            record_a=record_a,
            record_b=record_b,
            time_diff=time_diff,
            solution_count_diff=record_b.result_count - record_a.result_count,
            status_a=record_a.stats.status,
            status_b=record_b.stats.status,
            fairness_score_diff=record_b.stats.fairness_score - record_a.stats.fairness_score,
            coverage_a=record_a.result_count,
            coverage_b=record_b.result_count,
            coverage_diff=record_b.result_count - record_a.result_count,
        )

    def _cleanup_old_records(self) -> None:
        """Remove old history files if exceeding MAX_HISTORY_FILES."""
        if not self.history_dir.exists():
            return

        files = sorted(
            self.history_dir.glob("solve_record_*.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )

        if len(files) > MAX_HISTORY_FILES:
            for old_file in files[MAX_HISTORY_FILES:]:
                old_file.unlink()
                logger.debug(f"Removed old history record: {old_file}")


def load_history(
    history_dir: Optional[Path] = None,
    limit: Optional[int] = None,
) -> list[SolveRecord]:
    """
    Convenience function to load history.

    Args:
        history_dir: Directory containing history files
        limit: Maximum number of records to return

    Returns:
        List of SolveRecord objects
    """
    manager = HistoryManager(history_dir)
    return manager.load_history(limit=limit)


def get_latest_record(history_dir: Optional[Path] = None) -> Optional[SolveRecord]:
    """
    Convenience function to get the latest record.

    Args:
        history_dir: Directory containing history files

    Returns:
        Most recent SolveRecord or None
    """
    manager = HistoryManager(history_dir)
    return manager.get_latest()