"""
Stream Analyzer - 流式视频分析引擎
封装 DetectionPipeline 的流式调用，支持异步帧处理和实时推送。
"""
import asyncio
import logging
import threading
import time
from typing import Optional, Callable, Any
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from src.stream.session_manager import StreamSession, SessionStats, SessionStatus
from src.stream.alert_manager import AlertManager
from src.stream.entry_exit_detector import EntryExitDetector, EntryExitEvent, EventType
from src.stream.snapshot_manager import SnapshotManager, SnapshotRecord
from src.stream.callback_manager import CallbackManager
from src.pipeline import DetectionPipeline, PipelineConfig
from src.utils import VideoReader, VideoReaderError
from src.models import FrameResult, AlertInfo
from src.api.stream_schemas import (
    get_iso_timestamp,
    WSDetectionMessage,
    WSPersonResult,
    WSBehaviorResult,
    WSAlertMessage,
    WSAlertInfo,
    WSErrorMessage,
    WSSessionEndedMessage,
    WSEntryExitMessage,
    WSEntryExitStats,
    FinalStatsSchema,
)


logger = logging.getLogger(__name__)


class StreamAnalyzer:
    """
    流式视频分析器
    在后台线程中运行视频分析，通过回调推送结果。
    """
    
    def __init__(
        self,
        session: StreamSession,
        pipeline_config: PipelineConfig,
        snapshot_manager: Optional[SnapshotManager] = None,
        callback_manager: Optional[CallbackManager] = None,
        on_frame_result: Optional[Callable[[FrameResult], None]] = None,
        on_alert: Optional[Callable[[AlertInfo], None]] = None,
        on_entry_exit: Optional[Callable[[EntryExitEvent], None]] = None,
    ):
        """
        初始化流式分析器
        
        Args:
            session: 流式分析会话
            pipeline_config: 检测流水线配置
            snapshot_manager: 抓拍管理器（可选）
            callback_manager: 回调管理器（可选）
            on_frame_result: 帧结果回调
            on_alert: 告警回调
            on_entry_exit: 入场离场事件回调
        """
        self.session = session
        self._pipeline_config = pipeline_config
        self._snapshot_manager = snapshot_manager
        self._callback_manager = callback_manager
        self._on_frame_result = on_frame_result
        self._on_alert = on_alert
        self._on_entry_exit = on_entry_exit
        
        # 更新配置中的告警阈值
        self._pipeline_config.alert_thresholds = session.config.alert_thresholds
        self._pipeline_config.sample_interval = session.config.sample_interval
        
        # 检测流水线（延迟初始化）
        self._pipeline: Optional[DetectionPipeline] = None
        
        # 告警管理器
        self._alert_manager = AlertManager(
            thresholds=session.config.alert_thresholds,
            on_alert=self._handle_alert,
        )
        
        # 入场离场检测器
        self._entry_exit_detector = EntryExitDetector(
            exit_timeout=getattr(session.config, 'exit_timeout', 5.0),
            on_entry=self._handle_entry_exit_sync,
            on_exit=self._handle_entry_exit_sync,
        )
        
        # 后台线程
        self._executor: Optional[ThreadPoolExecutor] = None
        self._analysis_task: Optional[asyncio.Task] = None
        self._running = False
        
        # 事件循环引用（用于从后台线程调度协程）
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        
        # 当前帧缓存（用于抓拍）
        self._current_frame: Optional[np.ndarray] = None
        self._current_frame_lock = threading.Lock()
    
    def _init_pipeline(self) -> None:
        """初始化检测流水线"""
        if self._pipeline is None:
            self._pipeline = DetectionPipeline(
                self._pipeline_config,
                alert_callback=self._handle_alert_sync,
            )
            # 初始化检测器和跟踪器
            self._pipeline._init_detector()
            self._pipeline._init_tracker()
            self._pipeline._init_analyzer()
    
    def _handle_alert_sync(self, alert: AlertInfo) -> None:
        """同步告警处理（从检测线程调用）"""
        if self._loop and self._running:
            asyncio.run_coroutine_threadsafe(
                self._handle_alert(alert),
                self._loop
            )
    
    def _handle_entry_exit_sync(self, event: EntryExitEvent) -> None:
        """同步入场离场事件处理（从检测线程调用）"""
        if self._loop and self._running:
            asyncio.run_coroutine_threadsafe(
                self._handle_entry_exit(event),
                self._loop
            )
    
    async def _handle_entry_exit(self, event: EntryExitEvent) -> None:
        """异步入场离场事件处理"""
        # 更新会话统计
        self.session.entry_count = event.entry_count
        self.session.exit_count = event.exit_count
        self.session.peak_count = max(
            getattr(self.session, 'peak_count', 0),
            event.current_count
        )
        
        # 构建入场离场消息
        entry_exit_msg = WSEntryExitMessage(
            type=event.event_type.value,
            timestamp=get_iso_timestamp(),
            session_id=self.session.session_id,
            person_id=event.person_id,
            stats=WSEntryExitStats(
                current_count=event.current_count,
                entry_count=event.entry_count,
                exit_count=event.exit_count,
                peak_count=self._entry_exit_detector.get_peak_count(),
            )
        )
        
        # 广播入场离场消息
        await self.session.broadcast_message(entry_exit_msg.model_dump())
        
        # 发送回调
        if self._callback_manager and self._callback_manager.enabled:
            if event.event_type == EventType.ENTRY:
                await self._callback_manager.send_entry_callback(
                    session_id=self.session.session_id,
                    person_id=event.person_id,
                    current_count=event.current_count,
                    entry_count=event.entry_count,
                    exit_count=event.exit_count,
                )
            else:
                await self._callback_manager.send_exit_callback(
                    session_id=self.session.session_id,
                    person_id=event.person_id,
                    current_count=event.current_count,
                    entry_count=event.entry_count,
                    exit_count=event.exit_count,
                )
        
        # 调用外部回调
        if self._on_entry_exit:
            self._on_entry_exit(event)
        
        logger.info(f"{'入场' if event.event_type == EventType.ENTRY else '离场'}: person_id={event.person_id}, 当前人数={event.current_count}")
    
    async def _handle_alert(self, alert: AlertInfo) -> None:
        """异步告警处理"""
        self.session.increment_alerts()
        
        # 抓拍
        snapshot_id = None
        snapshot_url = None
        if self._snapshot_manager:
            with self._current_frame_lock:
                current_frame = self._current_frame
            
            if current_frame is not None:
                try:
                    # 获取人员边界框（从告警信息中获取，如果没有则使用默认值）
                    bbox = getattr(alert, 'bbox', [0, 0, 100, 100])
                    
                    record = self._snapshot_manager.capture(
                        frame=current_frame,
                        session_id=self.session.session_id,
                        person_id=alert.person_id,
                        alert_type=alert.alert_type,
                        bbox=bbox,
                        timestamp=alert.start_time,
                    )
                    snapshot_id = record.snapshot_id
                    snapshot_url = f"/api/v1/snapshots/{snapshot_id}"
                    logger.info(f"告警抓拍成功: {snapshot_id}")
                except Exception as e:
                    logger.error(f"告警抓拍失败: {e}")
        
        # 构建告警消息
        alert_msg = WSAlertMessage(
            timestamp=get_iso_timestamp(),
            session_id=self.session.session_id,
            alert=WSAlertInfo(
                alert_id=f"alert_{self.session.session_id}_{int(time.time()*1000)}",
                alert_type=alert.alert_type,
                severity="warning",
                person_id=alert.person_id,
                duration=alert.duration,
                start_time=get_iso_timestamp(),  # 简化处理
                message=alert.message,
                snapshot_id=snapshot_id,
                snapshot_url=snapshot_url,
            )
        )
        
        # 广播告警消息
        await self.session.broadcast_message(alert_msg.model_dump())
        
        # 发送回调
        if self._callback_manager and self._callback_manager.enabled:
            await self._callback_manager.send_alert_callback(
                session_id=self.session.session_id,
                person_id=alert.person_id,
                alert_type=alert.alert_type,
                duration=alert.duration,
                snapshot_id=snapshot_id,
                message=alert.message,
            )
        
        # 调用外部回调
        if self._on_alert:
            self._on_alert(alert)
        
        logger.warning(f"告警: {alert.message}")
    
    async def _broadcast_frame_result(self, result: FrameResult, video_timestamp: float) -> None:
        """广播帧检测结果"""
        # 更新会话状态
        self.session.update_frame_count()
        person_ids = [p.person_id for p in result.persons]
        self.session.update_persons(person_ids)
        
        # 更新入场离场检测器（事件通过回调处理）
        self._entry_exit_detector.update(person_ids, video_timestamp)
        
        # 检查告警
        for person in result.persons:
            alert = self._alert_manager.check_alert(
                person_id=person.person_id,
                behavior=person.behavior.behavior_type,
                timestamp=video_timestamp,
            )
            if alert:
                await self._handle_alert(alert)
        
        # 获取入场离场统计
        entry_exit_stats = self._entry_exit_detector.get_stats()
        
        # 构建检测消息
        persons = []
        for p in result.persons:
            duration = self._alert_manager.get_behavior_duration(p.person_id)
            persons.append(WSPersonResult(
                person_id=p.person_id,
                bbox=list(p.bbox),
                behavior=WSBehaviorResult(
                    type=p.behavior.behavior_type,
                    confidence=p.behavior.confidence,
                    description=p.behavior.description_cn,
                ),
                duration=duration,
            ))
        
        detection_msg = WSDetectionMessage(
            timestamp=get_iso_timestamp(),
            session_id=self.session.session_id,
            frame_idx=result.frame_idx,
            video_timestamp=video_timestamp,
            persons=persons,
        )
        
        # 将入场离场统计添加到消息中
        msg_dict = detection_msg.model_dump()
        msg_dict["stats"] = {
            "current_count": entry_exit_stats.current_count,
            "entry_count": entry_exit_stats.entry_count,
            "exit_count": entry_exit_stats.exit_count,
            "peak_count": entry_exit_stats.peak_count,
        }
        
        # 广播消息
        await self.session.broadcast_message(msg_dict)
        
        # 调用外部回调
        if self._on_frame_result:
            self._on_frame_result(result)
    
    def _run_analysis(self) -> None:
        """在后台线程中运行视频分析"""
        reader = None
        try:
            # 初始化流水线
            self._init_pipeline()
            
            # 打开视频源
            reader = VideoReader(self.session.source)
            fps = reader.get_fps()
            total_frames = reader.get_total_frames()
            
            logger.info(f"开始分析视频: {self.session.source}, FPS: {fps}, 总帧数: {total_frames}")
            
            # 标记会话开始
            self.session.start()
            
            for frame in reader:
                # 检查是否应该停止（在每次循环开始时立即检查）
                if self.session.should_stop() or not self._running:
                    logger.info(f"会话 {self.session.session_id} 收到停止信号，立即退出")
                    break
                
                # 检查pipeline是否还存在（可能在停止过程中被清理）
                if self._pipeline is None:
                    logger.info(f"会话 {self.session.session_id} pipeline已关闭，立即退出")
                    break
                
                # 缓存当前帧（用于抓拍）
                with self._current_frame_lock:
                    self._current_frame = frame.image.copy()
                
                # 再次检查停止标志（在处理帧之前）
                if self.session.should_stop() or not self._running:
                    logger.info(f"会话 {self.session.session_id} 在处理帧前收到停止信号")
                    break
                
                # 处理帧
                result = self._pipeline.process_frame(
                    frame.image,
                    frame.frame_idx,
                    frame.timestamp,
                    fps
                )
                
                # 判断是否是 VLM 分析帧（需要推送结果）
                # 再次检查pipeline和停止标志
                if self._pipeline and not self.session.should_stop() and self._pipeline._should_analyze(frame.frame_idx, fps):
                    # 调度异步广播
                    if self._loop:
                        asyncio.run_coroutine_threadsafe(
                            self._broadcast_frame_result(result, frame.timestamp),
                            self._loop
                        )
                
                # 简单的帧计数更新（非 VLM 帧也计数）
                self.session.frames_processed = frame.frame_idx + 1
            
            # 视频结束
            logger.info(f"视频分析完成: {self.session.source}")
            
            # 发送会话结束消息
            if self._loop and self._running:
                stats = self.session.stop()
                asyncio.run_coroutine_threadsafe(
                    self._broadcast_session_ended("video_ended", stats),
                    self._loop
                )
        
        except VideoReaderError as e:
            logger.error(f"视频读取错误: {e.message}")
            self.session.set_error(e.message)
            if self._loop:
                asyncio.run_coroutine_threadsafe(
                    self._broadcast_error(e.error_code, e.message),
                    self._loop
                )
        
        except Exception as e:
            logger.error(f"分析错误: {str(e)}", exc_info=True)
            self.session.set_error(str(e))
            if self._loop:
                asyncio.run_coroutine_threadsafe(
                    self._broadcast_error("ANALYSIS_ERROR", str(e)),
                    self._loop
                )
        
        finally:
            # 确保释放视频读取器
            if reader is not None:
                logger.info(f"释放会话 {self.session.session_id} 的视频读取器")
                reader.release()
            self._running = False
    
    async def _broadcast_error(self, error_code: str, message: str) -> None:
        """广播错误消息"""
        error_msg = WSErrorMessage(
            timestamp=get_iso_timestamp(),
            session_id=self.session.session_id,
            error_code=error_code,
            message=message,
        )
        await self.session.broadcast_message(error_msg.model_dump())
    
    async def _broadcast_session_ended(self, reason: str, stats: SessionStats) -> None:
        """广播会话结束消息"""
        ended_msg = WSSessionEndedMessage(
            timestamp=get_iso_timestamp(),
            session_id=self.session.session_id,
            reason=reason,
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
        await self.session.broadcast_message(ended_msg.model_dump())
    
    async def start(self) -> None:
        """启动流式分析"""
        if self._running:
            logger.warning(f"会话 {self.session.session_id} 已在运行")
            return
        
        self._running = True
        self._loop = asyncio.get_event_loop()
        
        # 在后台线程中运行分析
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="analyzer")
        self._executor.submit(self._run_analysis)
        
        logger.info(f"会话 {self.session.session_id} 分析已启动")
    
    async def stop(self) -> SessionStats:
        """停止流式分析"""
        logger.info(f"开始停止会话 {self.session.session_id}")
        
        # 立即设置停止标志
        self._running = False
        
        # 立即关闭流水线（这会停止所有处理）
        if self._pipeline:
            logger.info(f"关闭会话 {self.session.session_id} 的pipeline")
            self._pipeline.shutdown()
            self._pipeline = None
        
        # 获取入场离场统计
        entry_exit_stats = self._entry_exit_detector.get_stats()
        
        # 更新会话统计
        self.session.entry_count = entry_exit_stats.entry_count
        self.session.exit_count = entry_exit_stats.exit_count
        self.session.peak_count = entry_exit_stats.peak_count
        
        # 等待会话停止
        if self.session.is_running():
            stats = self.session.stop()
        else:
            stats = SessionStats(
                total_frames=self.session.frames_processed,
                total_persons_detected=len(self.session.unique_persons),
                total_alerts=self.session.alerts_count,
                duration_seconds=self.session.duration_seconds,
                entry_count=entry_exit_stats.entry_count,
                exit_count=entry_exit_stats.exit_count,
                peak_count=entry_exit_stats.peak_count,
            )
        
        # 关闭执行器（不等待，立即关闭）
        if self._executor:
            logger.info(f"关闭会话 {self.session.session_id} 的executor")
            self._executor.shutdown(wait=False)
            self._executor = None
        
        logger.info(f"会话 {self.session.session_id} 分析已完全停止")
        return stats
    
    def is_running(self) -> bool:
        """检查是否正在运行"""
        return self._running and self.session.is_running()
