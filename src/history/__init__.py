"""History module for scheduling solve records."""
from .manager import HistoryManager, load_history, get_latest_record

__all__ = ["HistoryManager", "load_history", "get_latest_record"]