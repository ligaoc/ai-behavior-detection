"""
Snapshot REST API Router
抓拍图片管理 REST API 路由。
"""
import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from src.stream.snapshot_manager import SnapshotManager, SnapshotRecord


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/snapshots", tags=["抓拍管理"])

# 全局抓拍管理器（由 server.py 初始化）
_snapshot_manager: Optional[SnapshotManager] = None


class SnapshotRecordSchema(BaseModel):
    """抓拍记录响应模型"""
    snapshot_id: str = Field(..., description="抓拍ID")
    session_id: str = Field(..., description="会话ID")
    person_id: int = Field(..., description="人员ID")
    alert_type: str = Field(..., description="告警类型")
    timestamp: float = Field(..., description="视频时间戳")
    bbox: list[int] = Field(..., description="边界框 [x1, y1, x2, y2]")
    created_at: str = Field(..., description="创建时间")


class SnapshotListResponse(BaseModel):
    """抓拍列表响应"""
    snapshots: list[SnapshotRecordSchema] = Field(..., description="抓拍记录列表")
    total: int = Field(..., description="总数")


class SnapshotDeleteResponse(BaseModel):
    """删除响应"""
    success: bool = Field(..., description="是否成功")
    message: str = Field(..., description="消息")


class SnapshotErrorResponse(BaseModel):
    """错误响应"""
    error_code: str = Field(..., description="错误码")
    error_message: str = Field(..., description="错误信息")


def get_snapshot_manager() -> SnapshotManager:
    """获取抓拍管理器依赖"""
    if _snapshot_manager is None:
        raise HTTPException(status_code=500, detail="抓拍管理器未初始化")
    return _snapshot_manager


def init_snapshot_router(snapshot_manager: SnapshotManager):
    """初始化抓拍路由"""
    global _snapshot_manager
    _snapshot_manager = snapshot_manager
    logger.info("抓拍路由已初始化")


@router.get(
    "",
    response_model=SnapshotListResponse,
    summary="获取抓拍列表",
    description="获取抓拍记录列表，支持按会话ID和告警类型筛选",
)
async def list_snapshots(
    session_id: Optional[str] = Query(None, description="按会话ID筛选"),
    alert_type: Optional[str] = Query(None, description="按告警类型筛选"),
    limit: int = Query(100, ge=1, le=1000, description="返回数量限制"),
    offset: int = Query(0, ge=0, description="偏移量"),
):
    """获取抓拍列表"""
    manager = get_snapshot_manager()
    
    records = manager.list_records(
        session_id=session_id,
        alert_type=alert_type,
        limit=limit,
        offset=offset,
    )
    
    total = manager.count_records(session_id=session_id, alert_type=alert_type)
    
    return SnapshotListResponse(
        snapshots=[
            SnapshotRecordSchema(
                snapshot_id=r.snapshot_id,
                session_id=r.session_id,
                person_id=r.person_id,
                alert_type=r.alert_type,
                timestamp=r.timestamp,
                bbox=r.bbox,
                created_at=r.created_at.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
            )
            for r in records
        ],
        total=total,
    )


@router.get(
    "/{snapshot_id}",
    responses={
        200: {"content": {"image/jpeg": {}, "image/png": {}}},
        404: {"model": SnapshotErrorResponse},
    },
    summary="获取抓拍图片",
    description="获取指定抓拍的图片文件",
)
async def get_snapshot_image(snapshot_id: str):
    """获取抓拍图片"""
    manager = get_snapshot_manager()
    
    record = manager.get_record(snapshot_id)
    if record is None:
        raise HTTPException(
            status_code=404,
            detail=SnapshotErrorResponse(
                error_code="SNAPSHOT_NOT_FOUND",
                error_message=f"抓拍记录不存在: {snapshot_id}",
            ).model_dump(),
        )
    
    image_data = manager.get_image(snapshot_id)
    if image_data is None:
        raise HTTPException(
            status_code=404,
            detail=SnapshotErrorResponse(
                error_code="IMAGE_NOT_FOUND",
                error_message=f"抓拍图片文件不存在: {snapshot_id}",
            ).model_dump(),
        )
    
    # 根据文件扩展名确定 MIME 类型
    if record.image_path.endswith(".png"):
        media_type = "image/png"
    else:
        media_type = "image/jpeg"
    
    return Response(content=image_data, media_type=media_type)


@router.get(
    "/{snapshot_id}/info",
    response_model=SnapshotRecordSchema,
    responses={404: {"model": SnapshotErrorResponse}},
    summary="获取抓拍信息",
    description="获取指定抓拍的元数据信息",
)
async def get_snapshot_info(snapshot_id: str):
    """获取抓拍信息"""
    manager = get_snapshot_manager()
    
    record = manager.get_record(snapshot_id)
    if record is None:
        raise HTTPException(
            status_code=404,
            detail=SnapshotErrorResponse(
                error_code="SNAPSHOT_NOT_FOUND",
                error_message=f"抓拍记录不存在: {snapshot_id}",
            ).model_dump(),
        )
    
    return SnapshotRecordSchema(
        snapshot_id=record.snapshot_id,
        session_id=record.session_id,
        person_id=record.person_id,
        alert_type=record.alert_type,
        timestamp=record.timestamp,
        bbox=record.bbox,
        created_at=record.created_at.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
    )


@router.delete(
    "/{snapshot_id}",
    response_model=SnapshotDeleteResponse,
    responses={404: {"model": SnapshotErrorResponse}},
    summary="删除抓拍",
    description="删除指定的抓拍记录和图片文件",
)
async def delete_snapshot(snapshot_id: str):
    """删除抓拍"""
    manager = get_snapshot_manager()
    
    if not manager.exists(snapshot_id):
        raise HTTPException(
            status_code=404,
            detail=SnapshotErrorResponse(
                error_code="SNAPSHOT_NOT_FOUND",
                error_message=f"抓拍记录不存在: {snapshot_id}",
            ).model_dump(),
        )
    
    success = manager.delete(snapshot_id)
    
    return SnapshotDeleteResponse(
        success=success,
        message="抓拍已删除" if success else "删除失败",
    )
