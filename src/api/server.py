"""
FastAPI server for the AI Behavior Detection System.
"""
import os
import logging
from typing import Dict, Any
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src import __version__
from src.api.schemas import (
    DetectRequest,
    DetectResponse,
    TaskStatusResponse,
    ErrorResponseSchema,
    HealthResponse,
    FrameResultSchema,
    PersonSchema,
    BehaviorSchema,
    AlertSchema,
)
from src.pipeline import DetectionPipeline, PipelineConfig
from src.config import load_config
from src.utils import VideoReaderError
from src.models import ErrorCodes
from src.stream.session_manager import SessionManager
from src.stream.snapshot_manager import SnapshotManager
from src.stream.callback_manager import CallbackManager
from src.analyzers.model_manager import get_model_manager


logger = logging.getLogger(__name__)

# 任务存储
tasks: Dict[str, Dict[str, Any]] = {}

# 全局 pipeline 实例
pipeline: DetectionPipeline = None

# 全局会话管理器
session_manager: SessionManager = None

# 全局抓拍管理器
snapshot_manager: SnapshotManager = None

# 全局回调管理器
callback_manager: CallbackManager = None

# Pipeline 配置（供流式分析使用）
pipeline_config: PipelineConfig = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    global pipeline, session_manager, snapshot_manager, callback_manager, pipeline_config
    
    # 启动时初始化
    logger.info("初始化检测流水线...")
    
    # 从配置文件加载配置
    app_config = load_config()
    pipeline_config = app_config.to_pipeline_config()
    
    logger.info(f"VLM 模型类型: {pipeline_config.vlm_model_type}")
    logger.info(f"VLM 模型名称: {pipeline_config.vlm_model_name}")
    logger.info(f"设备: {pipeline_config.device}")
    
    pipeline = DetectionPipeline(pipeline_config)
    logger.info("检测流水线初始化完成")
    
    # 预加载 VLM 模型（避免首次请求时加载）
    logger.info("预加载 VLM 模型...")
    model_manager = get_model_manager()
    try:
        model_manager.preload_model(
            model_type=pipeline_config.vlm_model_type,
            model_name=pipeline_config.vlm_model_name,
            device=pipeline_config.device,
            max_new_tokens=pipeline_config.vlm_max_tokens,
            temperature=pipeline_config.vlm_temperature,
        )
        logger.info("VLM 模型预加载完成")
    except Exception as e:
        logger.warning(f"VLM 模型预加载失败（将在首次请求时加载）: {e}")
    
    # 初始化会话管理器
    session_manager = SessionManager(max_sessions=10)
    logger.info("会话管理器初始化完成")
    
    # 初始化抓拍管理器
    snapshot_manager = SnapshotManager(storage_path="./snapshots")
    logger.info("抓拍管理器初始化完成")
    
    # 初始化回调管理器（默认禁用，由会话配置启用）
    callback_manager = CallbackManager()
    logger.info("回调管理器初始化完成")
    
    # 初始化流式分析路由
    from src.api.stream_router import init_stream_router
    from src.api.websocket_handler import init_websocket_handler
    from src.api.snapshot_router import init_snapshot_router
    init_stream_router(session_manager, pipeline_config, snapshot_manager, callback_manager)
    init_websocket_handler(session_manager)
    init_snapshot_router(snapshot_manager)
    logger.info("流式分析模块初始化完成")
    
    yield
    
    # 关闭时清理
    logger.info("关闭检测服务...")
    
    # 停止所有活跃会话
    if session_manager:
        for session in session_manager.list_sessions():
            await session_manager.stop_session(session.session_id)
    
    # 释放 VLM 模型资源
    model_manager = get_model_manager()
    model_manager.shutdown()
    logger.info("VLM 模型资源已释放")


app = FastAPI(
    title="AI 行为检测服务",
    description="基于 YOLO11 + Qwen3-VL-8B 的人员行为检测 API，支持流式实时分析",
    version=__version__,
    lifespan=lifespan
)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册流式分析路由
from src.api.stream_router import router as stream_router
from src.api.websocket_handler import router as ws_router
from src.api.snapshot_router import router as snapshot_router
app.include_router(stream_router)
app.include_router(ws_router)
app.include_router(snapshot_router)


@app.exception_handler(VideoReaderError)
async def video_reader_error_handler(request, exc: VideoReaderError):
    """视频读取错误处理"""
    return JSONResponse(
        status_code=400,
        content=ErrorResponseSchema(
            error_code=exc.error_code,
            error_message=exc.message
        ).model_dump()
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc: Exception):
    """通用异常处理"""
    logger.error(f"未处理的异常: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content=ErrorResponseSchema(
            error_code=ErrorCodes.INTERNAL_ERROR,
            error_message=f"内部错误: {str(exc)}"
        ).model_dump()
    )


@app.get("/health", response_model=HealthResponse, tags=["系统"])
async def health_check():
    """健康检查"""
    return HealthResponse(status="ok", version=__version__)


@app.post("/api/v1/detect", response_model=DetectResponse, tags=["检测"])
async def detect_video(request: DetectRequest):
    """
    检测视频中的人员行为。
    
    - **video_path**: 本地视频文件路径
    - **sample_interval**: VLM 抽帧间隔（秒），默认 1.0
    """
    global pipeline
    
    # 验证视频文件
    if not os.path.exists(request.video_path):
        raise HTTPException(
            status_code=400,
            detail=ErrorResponseSchema(
                error_code=ErrorCodes.VIDEO_NOT_FOUND,
                error_message=f"视频文件不存在: {request.video_path}"
            ).model_dump()
        )
    
    # 更新抽帧间隔
    if request.sample_interval:
        pipeline.config.sample_interval = request.sample_interval
        pipeline._sample_interval = pipeline.config.validate_sample_interval()
    
    # 执行检测
    try:
        result = pipeline.process_video(request.video_path)
        
        # 获取告警列表
        alerts = pipeline.get_alerts()
        
        # 转换为响应格式
        return DetectResponse(
            task_id=result.task_id,
            video_path=result.video_path,
            total_frames=result.total_frames,
            fps=result.fps,
            results=[
                FrameResultSchema(
                    frame_idx=fr.frame_idx,
                    timestamp=fr.timestamp,
                    persons=[
                        PersonSchema(
                            person_id=p.person_id,
                            bbox=list(p.bbox),
                            behavior=BehaviorSchema(
                                behavior_type=p.behavior.behavior_type,
                                confidence=p.behavior.confidence,
                                description_cn=p.behavior.description_cn
                            )
                        )
                        for p in fr.persons
                    ]
                )
                for fr in result.results
            ],
            summary={k: v for k, v in result.summary.items()},
            alerts=[
                AlertSchema(
                    person_id=a.person_id,
                    alert_type=a.alert_type,
                    duration=a.duration,
                    start_time=a.start_time,
                    message=a.message
                )
                for a in alerts
            ]
        )
    except VideoReaderError as e:
        raise HTTPException(
            status_code=400,
            detail=ErrorResponseSchema(
                error_code=e.error_code,
                error_message=e.message
            ).model_dump()
        )


@app.get("/api/v1/status/{task_id}", response_model=TaskStatusResponse, tags=["任务"])
async def get_task_status(task_id: str):
    """获取任务状态"""
    if task_id not in tasks:
        raise HTTPException(
            status_code=404,
            detail=ErrorResponseSchema(
                error_code="TASK_NOT_FOUND",
                error_message=f"任务不存在: {task_id}"
            ).model_dump()
        )
    
    task = tasks[task_id]
    return TaskStatusResponse(
        task_id=task_id,
        status=task.get("status", "unknown"),
        progress=task.get("progress", 0.0),
        message=task.get("message")
    )


@app.get("/api/v1/result/{task_id}", response_model=DetectResponse, tags=["任务"])
async def get_task_result(task_id: str):
    """获取任务结果"""
    if task_id not in tasks:
        raise HTTPException(
            status_code=404,
            detail=ErrorResponseSchema(
                error_code="TASK_NOT_FOUND",
                error_message=f"任务不存在: {task_id}"
            ).model_dump()
        )
    
    task = tasks[task_id]
    if task.get("status") != "completed":
        raise HTTPException(
            status_code=400,
            detail=ErrorResponseSchema(
                error_code="TASK_NOT_COMPLETED",
                error_message=f"任务尚未完成: {task_id}"
            ).model_dump()
        )
    
    return task.get("result")


def run_server(host: str = "0.0.0.0", port: int = 8000):
    """启动服务器"""
    import uvicorn
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    run_server()
