"""Base notifier interface."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass
class NotificationResult:
    """Result of a notification attempt."""
    success: bool
    message: str
    error: Optional[str] = None


class BaseNotifier(ABC):
    """Abstract base class for notifiers."""

    @abstractmethod
    def send(self, title: str, content: str, **kwargs) -> NotificationResult:
        """Send a notification.

        Args:
            title: Notification title
            content: Notification content
            **kwargs: Additional platform-specific parameters

        Returns:
            NotificationResult with success status and message
        """
        pass

    @abstractmethod
    def validate_config(self) -> bool:
        """Validate notifier configuration.

        Returns:
            True if configuration is valid, False otherwise
        """
        pass

    def format_schedule_message(self, schedule_data: dict) -> tuple[str, str]:
        """Format schedule data into title and content.

        Args:
            schedule_data: Schedule result data

        Returns:
            Tuple of (title, content)
        """
        total_assignments = schedule_data.get("total_assignments", 0)
        day_shifts = schedule_data.get("day_shifts", 0)
        night_shifts = schedule_data.get("night_shifts", 0)
        uncovered = schedule_data.get("uncovered_shifts", 0)

        title = "排班结果已生成"
        content = (
            f"总排班数: {total_assignments}\n"
            f"白班: {day_shifts}\n"
            f"夜班: {night_shifts}\n"
            f"未覆盖: {uncovered}"
        )
        return title, content