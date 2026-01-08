"""
Stream Analysis Module - 流式视频分析模块
"""
from src.stream.session_manager import SessionManager, StreamSession, SessionConfig
from src.stream.stream_analyzer import StreamAnalyzer
from src.stream.alert_manager import AlertManager
from src.stream.entry_exit_detector import (
    EntryExitDetector,
    EntryExitEvent,
    EntryExitStats,
    EventType,
)
from src.stream.snapshot_manager import SnapshotManager, SnapshotRecord
from src.stream.callback_manager import (
    CallbackManager,
    CallbackPayload,
    CallbackResult,
    CallbackEventType,
)

__all__ = [
    "SessionManager",
    "StreamSession",
    "SessionConfig",
    "StreamAnalyzer",
    "AlertManager",
    "EntryExitDetector",
    "EntryExitEvent",
    "EntryExitStats",
    "EventType",
    "SnapshotManager",
    "SnapshotRecord",
    "CallbackManager",
    "CallbackPayload",
    "CallbackResult",
    "CallbackEventType",
]
