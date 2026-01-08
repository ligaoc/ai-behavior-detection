"""
Stream Analysis REST API Router
流式分析 REST API 路由，提供会话管理和配置查询接口。
"""
import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends

from src.api.stream_schemas import (
    CreateSessionRequest,
    SessionResponse,
    SessionStatusResponse,
    SessionListResponse,
    SessionStopResponse,
    StreamConfigResponse,
    StreamErrorResponse,
    FinalStatsSchema,
    get_iso_timestamp,
    SessionConfigRequest,
    TestConnectionRequest,
    TestConnectionResponse,
    StreamInfo,
)
from src.stream.session_manager import SessionManager, SessionConfig, SessionStatus
from src.stream.stream_analyzer import StreamAnalyzer
from src.stream.snapshot_manager import SnapshotManager
from src.stream.callback_manager import CallbackManager
from src.pipeline import PipelineConfig
from src.config import load_config


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/stream", tags=["流式分析"])

# 全局会话管理器（由 server.py 初始化）
_session_manager: Optional[SessionManager] = None
# 全局抓拍管理器
_snapshot_manager: Optional[SnapshotManager] = None
# 全局回调管理器
_callback_manager: Optional[CallbackManager] = None
# 分析器映射：session_id -> StreamAnalyzer
_analyzers: dict = {}
# Pipeline 配置
_pipeline_config: Optional[PipelineConfig] = None


def get_session_manager() -> SessionManager:
    """获取会话管理器依赖"""
    if _session_manager is None:
        raise HTTPException(status_code=500, detail="会话管理器未初始化")
    return _session_manager


def init_stream_router(
    session_manager: SessionManager,
    pipeline_config: PipelineConfig,
    snapshot_manager: Optional[SnapshotManager] = None,
    callback_manager: Optional[CallbackManager] = None,
):
    """初始化流式分析路由"""
    global _session_manager, _pipeline_config, _snapshot_manager, _callback_manager
    _session_manager = session_manager
    _pipeline_config = pipeline_config
    _snapshot_manager = snapshot_manager
    _callback_manager = callback_manager
    logger.info("流式分析路由已初始化")


@router.post(
    "/sessions",
    response_model=SessionResponse,
    responses={400: {"model": StreamErrorResponse}, 429: {"model": StreamErrorResponse}},
    summary="创建分析会话",
    description="创建新的视频流分析会话，支持 RTSP、HTTP 流和本地文件",
)
async def create_session(request: CreateSessionRequest):
    """创建分析会话"""
    manager = get_session_manager()
    
    try:
        # 创建会话配置
        config = SessionConfig.from_request(request.config)
        
        # 创建会话
        session = await manager.create_session(
            source=request.source,
            source_type=request.source_type if request.source_type != "auto" else None,
            config=config,
        )
        
        # 为会话创建独立的回调管理器（如果配置了回调）
        session_callback_manager = None
        if config.callback_url and config.callback_secret:
            session_callback_manager = CallbackManager(
                callback_url=config.callback_url,
                callback_secret=config.callback_secret,
            )
        elif _callback_manager and _callback_manager.enabled:
            # 使用全局回调管理器
            session_callback_manager = _callback_manager
        
        # 创建分析器并启动
        analyzer = StreamAnalyzer(
            session=session,
            pipeline_config=_pipeline_config,
            snapshot_manager=_snapshot_manager,
            callback_manager=session_callback_manager,
        )
        _analyzers[session.session_id] = analyzer
        
        # 启动分析
        await analyzer.start()
        
        return SessionResponse(
            session_id=session.session_id,
            status=session.status.value,
            source=session.source,
            source_type=session.source_type,
            created_at=get_iso_timestamp(),
            websocket_url=session.websocket_url,
        )
    
    except ValueError as e:
        if "最大会话数" in str(e):
            raise HTTPException(
                status_code=429,
                detail=StreamErrorResponse(
                    error_code="MAX_SESSIONS_REACHED",
                    error_message=str(e),
                ).model_dump(),
            )
        raise HTTPException(
            status_code=400,
            detail=StreamErrorResponse(
                error_code="INVALID_REQUEST",
                error_message=str(e),
            ).model_dump(),
        )
    except Exception as e:
        logger.error(f"创建会话失败: {e}", exc_info=True)
        raise HTTPException(
            status_code=400,
            detail=StreamErrorResponse(
                error_code="SESSION_CREATE_FAILED",
                error_message=str(e),
            ).model_dump(),
        )


@router.get(
    "/sessions",
    response_model=SessionListResponse,
    summary="获取会话列表",
    description="获取所有活跃的分析会话列表",
)
async def list_sessions(include_stopped: bool = False):
    """获取会话列表"""
    manager = get_session_manager()
    sessions = manager.list_sessions(include_stopped=include_stopped)
    
    return SessionListResponse(
        sessions=[
            SessionStatusResponse(**s.get_status_dict())
            for s in sessions
        ],
        total=len(sessions),
    )


@router.get(
    "/sessions/{session_id}",
    response_model=SessionStatusResponse,
    responses={404: {"model": StreamErrorResponse}},
    summary="获取会话详情",
    description="获取指定会话的详细状态信息",
)
async def get_session(session_id: str):
    """获取会话详情"""
    manager = get_session_manager()
    session = manager.get_session(session_id)
    
    if session is None:
        raise HTTPException(
            status_code=404,
            detail=StreamErrorResponse(
                error_code="SESSION_NOT_FOUND",
                error_message=f"会话不存在: {session_id}",
            ).model_dump(),
        )
    
    return SessionStatusResponse(**session.get_status_dict())


@router.delete(
    "/sessions/{session_id}",
    response_model=SessionStopResponse,
    responses={404: {"model": StreamErrorResponse}, 400: {"model": StreamErrorResponse}},
    summary="停止会话",
    description="停止指定的分析会话并返回最终统计信息",
)
async def stop_session(session_id: str):
    """停止会话"""
    manager = get_session_manager()
    session = manager.get_session(session_id)
    
    if session is None:
        raise HTTPException(
            status_code=404,
            detail=StreamErrorResponse(
                error_code="SESSION_NOT_FOUND",
                error_message=f"会话不存在: {session_id}",
            ).model_dump(),
        )
    
    # 停止分析器
    analyzer = _analyzers.get(session_id)
    if analyzer:
        await analyzer.stop()
        del _analyzers[session_id]
    
    # 停止会话
    stats = await manager.stop_session(session_id)
    
    return SessionStopResponse(
        session_id=session_id,
        status="stopped",
        final_stats=FinalStatsSchema(
            total_frames=stats.total_frames,
            total_persons_detected=stats.total_persons_detected,
            total_alerts=stats.total_alerts,
            duration_seconds=stats.duration_seconds,
            entry_count=stats.entry_count,
            exit_count=stats.exit_count,
            peak_count=stats.peak_count,
        ),
    )


@router.get(
    "/config",
    response_model=StreamConfigResponse,
    summary="获取系统配置",
    description="获取流式分析系统的配置信息，包括支持的行为类型和默认阈值",
)
async def get_stream_config():
    """获取系统配置"""
    return StreamConfigResponse(
        supported_behaviors=["sleeping", "using_phone", "normal"],
        default_thresholds={"using_phone": 10.0, "sleeping": 10.0},
        sample_interval_range=[0.5, 5.0],
    )


@router.post(
    "/test-connection",
    response_model=TestConnectionResponse,
    responses={400: {"model": StreamErrorResponse}},
    summary="测试视频流连接",
    description="测试视频流连接是否可用，并返回流信息（分辨率、帧率等）",
)
async def test_connection(request: TestConnectionRequest):
    """测试视频流连接"""
    import cv2
    
    source = request.source
    
    try:
        # 尝试打开视频源
        cap = cv2.VideoCapture(source)
        
        if not cap.isOpened():
            return TestConnectionResponse(
                success=False,
                message=f"无法连接到视频源: {source}",
            )
        
        # 获取视频信息
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        # 尝试读取一帧验证
        ret, frame = cap.read()
        cap.release()
        
        if not ret or frame is None:
            return TestConnectionResponse(
                success=False,
                message=f"连接成功但无法读取视频帧: {source}",
            )
        
        # 计算时长（仅文件有效）
        duration = None
        if total_frames > 0 and fps > 0:
            duration = total_frames / fps
        
        return TestConnectionResponse(
            success=True,
            message="连接成功",
            stream_info=StreamInfo(
                width=width,
                height=height,
                fps=fps if fps > 0 else 25.0,
                total_frames=total_frames if total_frames > 0 else None,
                duration=duration,
            ),
        )
    
    except Exception as e:
        logger.error(f"测试连接失败: {e}", exc_info=True)
        return TestConnectionResponse(
            success=False,
            message=f"连接测试失败: {str(e)}",
        )
