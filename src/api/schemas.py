"""
Pydantic schemas for API request/response models.
"""
from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field


class DetectRequest(BaseModel):
    """检测请求"""
    video_path: str = Field(..., description="视频文件路径")
    sample_interval: Optional[float] = Field(
        default=1.0,
        ge=0.5,
        le=5.0,
        description="VLM 抽帧间隔（秒）"
    )


class BehaviorSchema(BaseModel):
    """行为结果"""
    behavior_type: str = Field(..., description="行为类型")
    confidence: float = Field(..., ge=0.0, le=1.0, description="置信度")
    description_cn: str = Field(..., description="中文描述")


class PersonSchema(BaseModel):
    """人员检测结果"""
    person_id: int = Field(..., description="人员 ID")
    bbox: List[int] = Field(..., min_length=4, max_length=4, description="边界框 [x1, y1, x2, y2]")
    behavior: BehaviorSchema = Field(..., description="行为结果")


class FrameResultSchema(BaseModel):
    """帧检测结果"""
    frame_idx: int = Field(..., ge=0, description="帧索引")
    timestamp: float = Field(..., ge=0.0, description="时间戳（秒）")
    persons: List[PersonSchema] = Field(default_factory=list, description="人员列表")


class AlertSchema(BaseModel):
    """告警信息"""
    person_id: int = Field(..., description="人员 ID")
    alert_type: str = Field(..., description="告警类型: using_phone, sleeping")
    duration: float = Field(..., ge=0.0, description="持续时间（秒）")
    start_time: float = Field(..., ge=0.0, description="开始时间戳（秒）")
    message: str = Field(..., description="告警消息")


class DetectResponse(BaseModel):
    """检测响应"""
    task_id: str = Field(..., description="任务 ID")
    video_path: str = Field(..., description="视频文件路径")
    total_frames: int = Field(..., ge=0, description="总帧数")
    fps: float = Field(..., ge=0.0, description="帧率")
    results: List[FrameResultSchema] = Field(default_factory=list, description="检测结果")
    summary: Dict[int, str] = Field(default_factory=dict, description="人员行为摘要")
    alerts: List[AlertSchema] = Field(default_factory=list, description="告警列表")


class TaskStatusResponse(BaseModel):
    """任务状态响应"""
    task_id: str = Field(..., description="任务 ID")
    status: str = Field(..., description="任务状态: pending, processing, completed, failed")
    progress: float = Field(default=0.0, ge=0.0, le=1.0, description="进度 0-1")
    message: Optional[str] = Field(default=None, description="状态消息")


class ErrorResponseSchema(BaseModel):
    """错误响应"""
    error_code: str = Field(..., description="错误码")
    error_message: str = Field(..., description="错误消息")
    details: Optional[Dict[str, Any]] = Field(default=None, description="详细信息")


class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str = Field(default="ok", description="服务状态")
    version: str = Field(..., description="版本号")
