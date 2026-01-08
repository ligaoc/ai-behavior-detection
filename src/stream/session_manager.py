"""
Session Manager - 流式分析会话管理器
管理多个视频分析会话的生命周期、WebSocket 客户端连接和消息广播。
"""
import asyncio
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Set, Any, Callable
from enum import Enum

from fastapi import WebSocket


logger = logging.getLogger(__name__)


class SessionStatus(str, Enum):
    """会话状态枚举"""
    PENDING = "pending"
    RUNNING = "running"
    STOPPED = "stopped"
    ERROR = "error"


@dataclass
class SessionConfig:
    """会话配置"""
    sample_interval: float = 1.0
    alert_thresholds: Dict[str, float] = field(default_factory=lambda: {
        "using_phone": 10.0,
        "sleeping": 10.0,
    })
    # 回调配置
    callback_url: Optional[str] = None
    callback_secret: Optional[str] = None
    # 入场离场检测配置
    exit_timeout: float = 5.0
    
    @classmethod
    def from_request(cls, config_request: Optional[Any]) -> "SessionConfig":
        """从请求创建配置"""
        if config_request is None:
            return cls()
        
        thresholds = config_request.alert_thresholds
        if thresholds is None:
            thresholds = {"using_phone": 10.0, "sleeping": 10.0}
        
        return cls(
            sample_interval=config_request.sample_interval or 1.0,
            alert_thresholds=thresholds,
            callback_url=getattr(config_request, 'callback_url', None),
            callback_secret=getattr(config_request, 'callback_secret', None),
            exit_timeout=getattr(config_request, 'exit_timeout', 5.0),
        )


@dataclass
class SessionStats:
    """会话统计信息"""
    total_frames: int = 0
    total_persons_detected: int = 0
    total_alerts: int = 0
    duration_seconds: float = 0.0
    entry_count: int = 0
    exit_count: int = 0
    peak_count: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_frames": self.total_frames,
            "total_persons_detected": self.total_persons_detected,
            "total_alerts": self.total_alerts,
            "duration_seconds": round(self.duration_seconds, 2),
            "entry_count": self.entry_count,
            "exit_count": self.exit_count,
            "peak_count": self.peak_count,
        }


@dataclass
class PersonState:
    """人员状态"""
    person_id: int
    current_behavior: str = "unknown"
    behavior_start_time: float = 0.0
    duration: float = 0.0


class StreamSession:
    """
    流式分析会话
    管理单个视频分析任务的状态和资源。
    """
    
    def __init__(
        self,
        session_id: str,
        source: str,
        source_type: str,
        config: SessionConfig,
    ):
        self.session_id = session_id
        self.source = source
        self.source_type = source_type
        self.config = config
        self.status = SessionStatus.PENDING
        
        self.created_at = datetime.utcnow()
        self.started_at: Optional[datetime] = None
        self.stopped_at: Optional[datetime] = None
        
        self.frames_processed = 0
        self.current_persons: Dict[int, PersonState] = {}
        self.alerts_count = 0
        self.unique_persons: Set[int] = set()
        
        # 入场离场统计
        self.entry_count = 0
        self.exit_count = 0
        self.peak_count = 0
        
        # WebSocket 客户端集合
        self._websocket_clients: Set[WebSocket] = set()
        self._ws_lock = asyncio.Lock()
        
        # 分析器引用（由 StreamAnalyzer 设置）
        self._analyzer = None
        
        # 停止标志
        self._stop_event = asyncio.Event()
    
    @property
    def websocket_url(self) -> str:
        """获取 WebSocket 连接地址"""
        return f"/ws/v1/sessions/{self.session_id}"
    
    @property
    def duration_seconds(self) -> float:
        """获取运行时长（秒）"""
        if self.started_at is None:
            return 0.0
        
        end_time = self.stopped_at or datetime.utcnow()
        return (end_time - self.started_at).total_seconds()
    
    def start(self) -> None:
        """标记会话开始"""
        self.status = SessionStatus.RUNNING
        self.started_at = datetime.utcnow()
        logger.info(f"会话 {self.session_id} 已启动")
    
    def stop(self) -> SessionStats:
        """停止会话并返回统计信息"""
        self.status = SessionStatus.STOPPED
        self.stopped_at = datetime.utcnow()
        self._stop_event.set()
        
        stats = SessionStats(
            total_frames=self.frames_processed,
            total_persons_detected=len(self.unique_persons),
            total_alerts=self.alerts_count,
            duration_seconds=self.duration_seconds,
            entry_count=self.entry_count,
            exit_count=self.exit_count,
            peak_count=self.peak_count,
        )
        
        logger.info(f"会话 {self.session_id} 已停止，统计: {stats.to_dict()}")
        return stats
    
    def set_error(self, error_message: str) -> None:
        """设置错误状态"""
        self.status = SessionStatus.ERROR
        self.stopped_at = datetime.utcnow()
        self._stop_event.set()
        logger.error(f"会话 {self.session_id} 错误: {error_message}")
    
    def is_running(self) -> bool:
        """检查会话是否正在运行"""
        return self.status == SessionStatus.RUNNING
    
    def should_stop(self) -> bool:
        """检查是否应该停止"""
        return self._stop_event.is_set()
    
    def update_frame_count(self, count: int = 1) -> None:
        """更新已处理帧数"""
        self.frames_processed += count
    
    def update_persons(self, person_ids: List[int]) -> None:
        """更新当前人员列表"""
        self.unique_persons.update(person_ids)
        # 更新当前人员状态
        current_ids = set(person_ids)
        # 移除不再出现的人员
        self.current_persons = {
            pid: state for pid, state in self.current_persons.items()
            if pid in current_ids
        }
        # 添加新人员
        for pid in person_ids:
            if pid not in self.current_persons:
                self.current_persons[pid] = PersonState(person_id=pid)
    
    def increment_alerts(self) -> None:
        """增加告警计数"""
        self.alerts_count += 1
    
    async def add_websocket_client(self, ws: WebSocket) -> None:
        """添加 WebSocket 客户端"""
        async with self._ws_lock:
            self._websocket_clients.add(ws)
            logger.info(f"会话 {self.session_id} 添加 WebSocket 客户端，当前数量: {len(self._websocket_clients)}")
    
    async def remove_websocket_client(self, ws: WebSocket) -> None:
        """移除 WebSocket 客户端"""
        async with self._ws_lock:
            self._websocket_clients.discard(ws)
            logger.info(f"会话 {self.session_id} 移除 WebSocket 客户端，当前数量: {len(self._websocket_clients)}")
    
    async def broadcast_message(self, message: dict) -> None:
        """向所有 WebSocket 客户端广播消息"""
        async with self._ws_lock:
            if not self._websocket_clients:
                return
            
            disconnected = []
            for ws in self._websocket_clients:
                try:
                    await ws.send_json(message)
                except Exception as e:
                    logger.warning(f"WebSocket 发送失败: {e}")
                    disconnected.append(ws)
            
            # 移除断开的连接
            for ws in disconnected:
                self._websocket_clients.discard(ws)
    
    def get_status_dict(self) -> Dict[str, Any]:
        """获取状态字典"""
        return {
            "session_id": self.session_id,
            "status": self.status.value,
            "source": self.source,
            "source_type": self.source_type,
            "created_at": self.created_at.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
            "frames_processed": self.frames_processed,
            "current_persons": len(self.current_persons),
            "duration_seconds": round(self.duration_seconds, 2),
            "alerts_count": self.alerts_count,
        }


class SessionManager:
    """
    会话管理器
    管理所有流式分析会话的创建、查询、停止和资源清理。
    """
    
    def __init__(self, max_sessions: int = 10):
        self._sessions: Dict[str, StreamSession] = {}
        self._max_sessions = max_sessions
        self._lock = asyncio.Lock()
    
    def _generate_session_id(self) -> str:
        """生成会话 ID"""
        return f"sess_{uuid.uuid4().hex[:12]}"
    
    def _detect_source_type(self, source: str) -> str:
        """自动检测视频源类型"""
        source_lower = source.lower()
        
        if source_lower.startswith("rtsp://"):
            return "rtsp"
        elif source_lower.startswith("http://") or source_lower.startswith("https://"):
            return "http"
        else:
            return "file"
    
    async def create_session(
        self,
        source: str,
        source_type: Optional[str] = None,
        config: Optional[SessionConfig] = None,
    ) -> StreamSession:
        """
        创建新的分析会话
        
        Args:
            source: 视频源地址
            source_type: 视频源类型，为 None 或 "auto" 时自动检测
            config: 会话配置
            
        Returns:
            StreamSession 对象
            
        Raises:
            ValueError: 达到最大会话数限制
        """
        async with self._lock:
            # 检查会话数限制
            active_count = sum(1 for s in self._sessions.values() if s.is_running())
            if active_count >= self._max_sessions:
                raise ValueError(f"达到最大会话数限制: {self._max_sessions}")
            
            # 生成会话 ID
            session_id = self._generate_session_id()
            
            # 检测视频源类型
            if source_type is None or source_type == "auto":
                source_type = self._detect_source_type(source)
            
            # 使用默认配置
            if config is None:
                config = SessionConfig()
            
            # 创建会话
            session = StreamSession(
                session_id=session_id,
                source=source,
                source_type=source_type,
                config=config,
            )
            
            self._sessions[session_id] = session
            logger.info(f"创建会话: {session_id}, 源: {source}, 类型: {source_type}")
            
            return session
    
    def get_session(self, session_id: str) -> Optional[StreamSession]:
        """获取会话"""
        return self._sessions.get(session_id)
    
    def list_sessions(self, include_stopped: bool = False) -> List[StreamSession]:
        """
        获取会话列表
        
        Args:
            include_stopped: 是否包含已停止的会话
            
        Returns:
            会话列表
        """
        if include_stopped:
            return list(self._sessions.values())
        
        return [s for s in self._sessions.values() if s.status != SessionStatus.STOPPED]
    
    async def stop_session(self, session_id: str) -> Optional[SessionStats]:
        """
        停止会话
        
        Args:
            session_id: 会话 ID
            
        Returns:
            SessionStats 如果会话存在，否则 None
        """
        session = self._sessions.get(session_id)
        if session is None:
            return None
        
        if session.status == SessionStatus.STOPPED:
            # 已经停止，返回当前统计
            return SessionStats(
                total_frames=session.frames_processed,
                total_persons_detected=len(session.unique_persons),
                total_alerts=session.alerts_count,
                duration_seconds=session.duration_seconds,
            )
        
        # 停止会话
        stats = session.stop()
        
        # 通知所有 WebSocket 客户端
        from src.api.stream_schemas import get_iso_timestamp
        await session.broadcast_message({
            "type": "session_ended",
            "timestamp": get_iso_timestamp(),
            "session_id": session_id,
            "reason": "stopped",
            "final_stats": stats.to_dict(),
        })
        
        return stats
    
    async def remove_session(self, session_id: str) -> bool:
        """
        移除会话（从内存中删除）
        
        Args:
            session_id: 会话 ID
            
        Returns:
            是否成功移除
        """
        async with self._lock:
            if session_id in self._sessions:
                session = self._sessions[session_id]
                if session.is_running():
                    session.stop()
                del self._sessions[session_id]
                logger.info(f"移除会话: {session_id}")
                return True
            return False
    
    async def cleanup_stopped_sessions(self, max_age_seconds: float = 3600) -> int:
        """
        清理已停止的会话
        
        Args:
            max_age_seconds: 最大保留时间（秒）
            
        Returns:
            清理的会话数量
        """
        async with self._lock:
            now = datetime.utcnow()
            to_remove = []
            
            for session_id, session in self._sessions.items():
                if session.status == SessionStatus.STOPPED and session.stopped_at:
                    age = (now - session.stopped_at).total_seconds()
                    if age > max_age_seconds:
                        to_remove.append(session_id)
            
            for session_id in to_remove:
                del self._sessions[session_id]
            
            if to_remove:
                logger.info(f"清理了 {len(to_remove)} 个已停止的会话")
            
            return len(to_remove)
    
    def get_active_session_count(self) -> int:
        """获取活跃会话数量"""
        return sum(1 for s in self._sessions.values() if s.is_running())
    
    def get_total_session_count(self) -> int:
        """获取总会话数量"""
        return len(self._sessions)
