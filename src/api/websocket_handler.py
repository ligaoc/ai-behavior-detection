"""
WebSocket Handler - WebSocket 连接处理
实现 WebSocket 端点，用于实时推送检测结果和告警。
"""
import logging
from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from src.stream.session_manager import SessionManager, SessionStatus
from src.api.stream_schemas import get_iso_timestamp, WSErrorMessage


logger = logging.getLogger(__name__)

router = APIRouter(tags=["WebSocket"])

# 全局会话管理器引用（由 server.py 设置）
_session_manager: Optional[SessionManager] = None


def init_websocket_handler(session_manager: SessionManager):
    """初始化 WebSocket 处理器"""
    global _session_manager
    _session_manager = session_manager
    logger.info("WebSocket 处理器已初始化")


@router.websocket("/ws/v1/sessions/{session_id}")
async def websocket_session(websocket: WebSocket, session_id: str):
    """
    WebSocket 会话端点
    
    连接到指定会话，接收实时检测结果和告警消息。
    
    消息类型：
    - detection: 检测结果
    - alert: 告警消息
    - status: 状态更新
    - error: 错误消息
    - session_ended: 会话结束
    """
    if _session_manager is None:
        await websocket.close(code=1011, reason="服务未初始化")
        return
    
    # 获取会话
    session = _session_manager.get_session(session_id)
    if session is None:
        await websocket.close(code=4004, reason=f"会话不存在: {session_id}")
        return
    
    # 接受连接
    await websocket.accept()
    logger.info(f"WebSocket 连接已建立: session={session_id}")
    
    # 添加到会话的客户端列表
    await session.add_websocket_client(websocket)
    
    try:
        # 发送初始状态
        await websocket.send_json({
            "type": "status",
            "timestamp": get_iso_timestamp(),
            "session_id": session_id,
            "status": session.status.value,
            "frames_processed": session.frames_processed,
            "current_persons": len(session.current_persons),
        })
        
        # 保持连接，等待消息或断开
        while True:
            # 检查会话状态
            if session.status in (SessionStatus.STOPPED, SessionStatus.ERROR):
                # 会话已结束，发送结束消息并关闭
                await websocket.send_json({
                    "type": "session_ended",
                    "timestamp": get_iso_timestamp(),
                    "session_id": session_id,
                    "reason": "stopped" if session.status == SessionStatus.STOPPED else "error",
                    "final_stats": {
                        "total_frames": session.frames_processed,
                        "total_persons_detected": len(session.unique_persons),
                        "total_alerts": session.alerts_count,
                        "duration_seconds": round(session.duration_seconds, 2),
                    },
                })
                break
            
            # 等待客户端消息（用于保持连接和接收控制命令）
            try:
                # 使用超时等待，以便定期检查会话状态
                data = await websocket.receive_text()
                
                # 处理客户端消息（目前只支持 ping）
                if data == "ping":
                    await websocket.send_json({
                        "type": "pong",
                        "timestamp": get_iso_timestamp(),
                    })
                
            except WebSocketDisconnect:
                logger.info(f"WebSocket 客户端断开: session={session_id}")
                break
    
    except Exception as e:
        logger.error(f"WebSocket 错误: {e}", exc_info=True)
        try:
            await websocket.send_json(
                WSErrorMessage(
                    timestamp=get_iso_timestamp(),
                    session_id=session_id,
                    error_code="WEBSOCKET_ERROR",
                    message=str(e),
                ).model_dump()
            )
        except:
            pass
    
    finally:
        # 从会话中移除客户端
        await session.remove_websocket_client(websocket)
        logger.info(f"WebSocket 连接已关闭: session={session_id}")
