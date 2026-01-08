"""
Pydantic schemas for Stream Analysis API.
流式分析 API 的请求/响应模型定义。
"""
from typing import List, Dict, Optional, Any, Literal
from datetime import datetime
from pydantic import BaseModel, Field


# ============== 请求模型 ==============

class SessionConfigRequest(BaseModel):
    """会话配置请求"""
    sample_interval: Optional[float] = Field(
        default=1.0,
        ge=0.5,
        le=5.0,
        description="VLM 抽帧间隔（秒）"
    )
    alert_thresholds: Optional[Dict[str, float]] = Field(
        default=None,
        description="告警阈值配置，如 {'using_phone': 5.0, 'sleeping': 10.0}"
    )
    callback_url: Optional[str] = Field(
        default=None,
        description="告警回调地址"
    )
    callback_secret: Optional[str] = Field(
        default=None,
        description="回调签名密钥"
    )
    exit_timeout: Optional[float] = Field(
        default=5.0,
        ge=1.0,
        le=30.0,
        description="离场判定超时时间（秒）"
    )


class CreateSessionRequest(BaseModel):
    """创建会话请求"""
    source: str = Field(..., description="视频源地址（RTSP/HTTP URL 或本地文件路径）")
    source_type: Optional[str] = Field(
        default="auto",
        description="视频源类型: auto, rtsp, http, file"
    )
    config: Optional[SessionConfigRequest] = Field(
        default=None,
        description="会话配置"
    )


class TestConnectionRequest(BaseModel):
    """测试连接请求"""
    source: str = Field(..., description="视频源地址")
    source_type: Optional[str] = Field(
        default="auto",
        description="视频源类型: auto, rtsp, http, file"
    )


class StreamInfo(BaseModel):
    """视频流信息"""
    width: int = Field(..., description="视频宽度")
    height: int = Field(..., description="视频高度")
    fps: float = Field(..., description="帧率")
    total_frames: Optional[int] = Field(default=None, description="总帧数（仅文件）")
    duration: Optional[float] = Field(default=None, description="时长（秒，仅文件）")


class TestConnectionResponse(BaseModel):
    """测试连接响应"""
    success: bool = Field(..., description="是否成功")
    message: str = Field(..., description="消息")
    stream_info: Optional[StreamInfo] = Field(default=None, description="视频流信息")


# ============== 响应模型 ==============

class SessionResponse(BaseModel):
    """创建会话响应"""
    session_id: str = Field(..., description="会话 ID")
    status: str = Field(..., description="会话状态: pending, running, stopped, error")
    source: str = Field(..., description="视频源地址")
    source_type: str = Field(..., description="视频源类型")
    created_at: str = Field(..., description="创建时间 (ISO 8601)")
    websocket_url: str = Field(..., description="WebSocket 连接地址")


class SessionStatusResponse(BaseModel):
    """会话状态响应"""
    session_id: str = Field(..., description="会话 ID")
    status: str = Field(..., description="会话状态")
    source: str = Field(..., description="视频源地址")
    source_type: str = Field(..., description="视频源类型")
    created_at: str = Field(..., description="创建时间 (ISO 8601)")
    frames_processed: int = Field(default=0, ge=0, description="已处理帧数")
    current_persons: int = Field(default=0, ge=0, description="当前检测到的人员数")
    duration_seconds: float = Field(default=0.0, ge=0.0, description="运行时长（秒）")
    alerts_count: int = Field(default=0, ge=0, description="告警数量")


class SessionListResponse(BaseModel):
    """会话列表响应"""
    sessions: List[SessionStatusResponse] = Field(default_factory=list, description="会话列表")
    total: int = Field(default=0, ge=0, description="总数")


class FinalStatsSchema(BaseModel):
    """最终统计信息"""
    total_frames: int = Field(default=0, ge=0, description="总处理帧数")
    total_persons_detected: int = Field(default=0, ge=0, description="检测到的总人员数")
    total_alerts: int = Field(default=0, ge=0, description="总告警数")
    duration_seconds: float = Field(default=0.0, ge=0.0, description="总运行时长（秒）")
    entry_count: int = Field(default=0, ge=0, description="入场总人次")
    exit_count: int = Field(default=0, ge=0, description="离场总人次")
    peak_count: int = Field(default=0, ge=0, description="峰值人数")


class SessionStopResponse(BaseModel):
    """停止会话响应"""
    session_id: str = Field(..., description="会话 ID")
    status: str = Field(default="stopped", description="会话状态")
    final_stats: FinalStatsSchema = Field(..., description="最终统计信息")


class StreamConfigResponse(BaseModel):
    """系统配置响应"""
    supported_behaviors: List[str] = Field(
        default_factory=lambda: ["sleeping", "using_phone", "normal"],
        description="支持的行为类型"
    )
    default_thresholds: Dict[str, float] = Field(
        default_factory=lambda: {"using_phone": 10.0, "sleeping": 10.0},
        description="默认告警阈值"
    )
    sample_interval_range: List[float] = Field(
        default_factory=lambda: [0.5, 5.0],
        description="抽帧间隔范围 [min, max]"
    )


# ============== WebSocket 消息模型 ==============

class WSBehaviorResult(BaseModel):
    """WebSocket 行为结果"""
    type: str = Field(..., description="行为类型")
    confidence: float = Field(..., ge=0.0, le=1.0, description="置信度")
    description: str = Field(..., description="中文描述")


class WSPersonResult(BaseModel):
    """WebSocket 人员检测结果"""
    person_id: int = Field(..., description="人员 ID")
    bbox: List[int] = Field(..., min_length=4, max_length=4, description="边界框 [x1, y1, x2, y2]")
    behavior: WSBehaviorResult = Field(..., description="行为结果")
    duration: float = Field(default=0.0, ge=0.0, description="当前行为持续时间（秒）")


class WSDetectionMessage(BaseModel):
    """WebSocket 检测结果消息"""
    type: Literal["detection"] = Field(default="detection", description="消息类型")
    timestamp: str = Field(..., description="时间戳 (ISO 8601)")
    session_id: str = Field(..., description="会话 ID")
    frame_idx: int = Field(..., ge=0, description="帧索引")
    video_timestamp: float = Field(..., ge=0.0, description="视频时间戳（秒）")
    persons: List[WSPersonResult] = Field(default_factory=list, description="人员列表")


class WSAlertInfo(BaseModel):
    """WebSocket 告警信息"""
    alert_id: str = Field(..., description="告警 ID")
    alert_type: str = Field(..., description="告警类型: using_phone, sleeping")
    severity: str = Field(default="warning", description="严重级别: info, warning, critical")
    person_id: int = Field(..., description="人员 ID")
    duration: float = Field(..., ge=0.0, description="持续时间（秒）")
    start_time: str = Field(..., description="开始时间 (ISO 8601)")
    message: str = Field(..., description="告警消息")
    snapshot_id: Optional[str] = Field(default=None, description="抓拍图片 ID")
    snapshot_url: Optional[str] = Field(default=None, description="抓拍图片 URL")


class WSAlertMessage(BaseModel):
    """WebSocket 告警消息"""
    type: Literal["alert"] = Field(default="alert", description="消息类型")
    timestamp: str = Field(..., description="时间戳 (ISO 8601)")
    session_id: str = Field(..., description="会话 ID")
    alert: WSAlertInfo = Field(..., description="告警信息")


class WSStatusMessage(BaseModel):
    """WebSocket 状态消息"""
    type: Literal["status"] = Field(default="status", description="消息类型")
    timestamp: str = Field(..., description="时间戳 (ISO 8601)")
    session_id: str = Field(..., description="会话 ID")
    status: str = Field(..., description="会话状态")
    frames_processed: int = Field(default=0, ge=0, description="已处理帧数")
    current_persons: int = Field(default=0, ge=0, description="当前人员数")


class WSErrorMessage(BaseModel):
    """WebSocket 错误消息"""
    type: Literal["error"] = Field(default="error", description="消息类型")
    timestamp: str = Field(..., description="时间戳 (ISO 8601)")
    session_id: str = Field(..., description="会话 ID")
    error_code: str = Field(..., description="错误码")
    message: str = Field(..., description="错误消息")


class WSSessionEndedMessage(BaseModel):
    """WebSocket 会话结束消息"""
    type: Literal["session_ended"] = Field(default="session_ended", description="消息类型")
    timestamp: str = Field(..., description="时间戳 (ISO 8601)")
    session_id: str = Field(..., description="会话 ID")
    reason: str = Field(..., description="结束原因: video_ended, stopped, error")
    final_stats: FinalStatsSchema = Field(..., description="最终统计信息")


class WSEntryExitStats(BaseModel):
    """入场离场统计"""
    current_count: int = Field(default=0, ge=0, description="当前人数")
    entry_count: int = Field(default=0, ge=0, description="入场总人次")
    exit_count: int = Field(default=0, ge=0, description="离场总人次")
    peak_count: int = Field(default=0, ge=0, description="峰值人数")


class WSEntryExitMessage(BaseModel):
    """WebSocket 入场离场事件消息"""
    type: Literal["entry", "exit"] = Field(..., description="消息类型: entry 或 exit")
    timestamp: str = Field(..., description="时间戳 (ISO 8601)")
    session_id: str = Field(..., description="会话 ID")
    person_id: int = Field(..., description="人员 ID")
    stats: WSEntryExitStats = Field(..., description="入场离场统计")


# ============== 错误响应模型 ==============

class StreamErrorResponse(BaseModel):
    """流式分析错误响应"""
    error_code: str = Field(..., description="错误码")
    error_message: str = Field(..., description="错误消息")
    details: Optional[Dict[str, Any]] = Field(default=None, description="详细信息")


# ============== 工具函数 ==============

def get_iso_timestamp() -> str:
    """获取 ISO 8601 格式的当前时间戳"""
    return datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def format_iso_timestamp(dt: datetime) -> str:
    """将 datetime 对象格式化为 ISO 8601 字符串"""
    return dt.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
