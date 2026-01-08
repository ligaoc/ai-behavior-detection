"""
Detection Pipeline - Orchestrates the complete detection workflow.
Supports async VLM inference and behavior duration alerts.
"""
from typing import List, Dict, Optional, Any, Callable
from dataclasses import dataclass, field
from concurrent.futures import ThreadPoolExecutor, Future
import logging
import time
import uuid
import threading

from src.models import (
    BehaviorResult,
    PersonResult,
    FrameResult,
    DetectionResponse,
    AlertInfo,
)
from src.detectors import PersonDetector, PersonTracker
from src.analyzers import BehaviorAnalyzer
from src.analyzers.model_manager import get_model_manager
from src.utils import VideoReader, crop_person_image


logger = logging.getLogger(__name__)


# 告警阈值配置
ALERT_THRESHOLDS = {
    "using_phone": 10.0,  # 玩手机超过 10 秒告警
    "sleeping": 10.0,     # 睡觉超过 10 秒告警
}

# 告警消息模板
ALERT_MESSAGES = {
    "using_phone": "ID-{person_id} 玩手机已持续 {duration:.1f} 秒，请注意！",
    "sleeping": "ID-{person_id} 睡觉已持续 {duration:.1f} 秒，请注意！",
}


@dataclass
class BehaviorTracker:
    """跟踪单个人员的行为持续时间"""
    current_behavior: str = "unknown"
    behavior_start_time: float = 0.0
    duration: float = 0.0
    alerted: bool = False  # 是否已发送告警
    
    def update(self, behavior: str, timestamp: float) -> Optional[AlertInfo]:
        """
        更新行为状态，返回告警信息（如果触发）
        
        Args:
            behavior: 当前检测到的行为
            timestamp: 当前时间戳
            
        Returns:
            AlertInfo 如果触发告警，否则 None
        """
        if behavior != self.current_behavior:
            # 行为变化，重置计时
            self.current_behavior = behavior
            self.behavior_start_time = timestamp
            self.duration = 0.0
            self.alerted = False
            return None
        
        # 行为持续，更新持续时间
        self.duration = timestamp - self.behavior_start_time
        
        # 检查是否需要告警
        threshold = ALERT_THRESHOLDS.get(behavior)
        if threshold and self.duration >= threshold and not self.alerted:
            self.alerted = True
            return True  # 标记需要生成告警
        
        return None


@dataclass
class PipelineConfig:
    """流水线配置"""
    # YOLO 配置
    yolo_model_path: str = "yolo11n.pt"
    yolo_confidence: float = 0.5
    yolo_iou_threshold: float = 0.45
    
    # 跟踪器配置
    tracker_type: str = "botsort"
    reid_weights: str = "osnet_x0_25_msmt17.pt"
    track_thresh: float = 0.5
    track_buffer: int = 60
    match_thresh: float = 0.5
    
    # VLM 配置
    vlm_model_name: str = "Qwen/Qwen2-VL-2B-Instruct"
    vlm_model_type: str = "qwen2-vl"
    vlm_max_tokens: int = 256
    vlm_temperature: float = 0.7
    
    # 抽帧配置
    sample_interval: float = 1.0  # 秒，VLM 推理的抽帧间隔
    
    # 告警配置
    alert_thresholds: Dict[str, float] = field(default_factory=lambda: {
        "using_phone": 10.0,
        "sleeping": 10.0,
    })
    
    # 设备配置
    device: str = "cuda"
    
    @classmethod
    def from_dict(cls, config: Dict[str, Any]) -> "PipelineConfig":
        """从字典创建配置"""
        analyzer_config = config.get("analyzer", {})
        
        current_model = analyzer_config.get("current_model", "qwen2-vl")
        models_config = analyzer_config.get("models", {})
        model_info = models_config.get(current_model, {})
        
        vlm_model_name = model_info.get("name") or analyzer_config.get("model_name", "Qwen/Qwen2-VL-2B-Instruct")
        vlm_model_type = model_info.get("type") or current_model
        
        # 读取告警阈值配置
        alert_config = config.get("alerts", {})
        alert_thresholds = {
            "using_phone": alert_config.get("using_phone_threshold", 10.0),
            "sleeping": alert_config.get("sleeping_threshold", 10.0),
        }
        
        # 读取跟踪器配置
        tracker_config = config.get("tracker", {})
        
        return cls(
            yolo_model_path=config.get("detector", {}).get("model_path", "yolo11n.pt"),
            yolo_confidence=config.get("detector", {}).get("confidence_threshold", 0.5),
            yolo_iou_threshold=config.get("detector", {}).get("iou_threshold", 0.45),
            tracker_type=tracker_config.get("type", "botsort"),
            reid_weights=tracker_config.get("reid_weights", "osnet_x0_25_msmt17.pt"),
            track_thresh=tracker_config.get("track_thresh", 0.5),
            track_buffer=tracker_config.get("track_buffer", 60),
            match_thresh=tracker_config.get("match_thresh", 0.5),
            vlm_model_name=vlm_model_name,
            vlm_model_type=vlm_model_type,
            vlm_max_tokens=analyzer_config.get("max_new_tokens", 256),
            vlm_temperature=analyzer_config.get("temperature", 0.7),
            sample_interval=analyzer_config.get("sample_interval", 1.0),
            alert_thresholds=alert_thresholds,
            device=config.get("detector", {}).get("device", "cuda"),
        )
    
    def validate_sample_interval(self) -> float:
        """验证并返回有效的抽帧间隔"""
        if 0.5 <= self.sample_interval <= 5.0:
            return self.sample_interval
        logger.warning(
            f"抽帧间隔 {self.sample_interval} 超出范围 [0.5, 5.0]，使用默认值 1.0"
        )
        return 1.0


@dataclass
class AsyncVLMTask:
    """异步 VLM 任务"""
    person_id: int
    future: Future
    submit_time: float


class DetectionPipeline:
    """
    检测流水线，协调各组件完成端到端检测。
    
    特性：
    - 异步 VLM 推理，不阻塞主流程
    - 行为持续时间跟踪
    - 超时告警机制
    
    Usage:
        config = PipelineConfig()
        pipeline = DetectionPipeline(config)
        results = pipeline.process_video("video.mp4")
    """
    
    def __init__(self, config: PipelineConfig, alert_callback: Optional[Callable[[AlertInfo], None]] = None):
        """
        初始化检测流水线。
        
        Args:
            config: 流水线配置
            alert_callback: 告警回调函数，当触发告警时调用
        """
        self.config = config
        self._sample_interval = config.validate_sample_interval()
        self._alert_callback = alert_callback
        
        # 更新全局告警阈值
        global ALERT_THRESHOLDS
        ALERT_THRESHOLDS = config.alert_thresholds
        
        # 初始化组件
        self._detector: Optional[PersonDetector] = None
        self._tracker: Optional[PersonTracker] = None
        self._analyzer: Optional[BehaviorAnalyzer] = None
        
        # 行为缓存：person_id -> 最近的行为结果
        self._behavior_cache: Dict[int, BehaviorResult] = {}
        
        # 行为持续时间跟踪：person_id -> BehaviorTracker
        self._behavior_trackers: Dict[int, BehaviorTracker] = {}
        
        # 告警列表
        self._alerts: List[AlertInfo] = []
        
        # 异步 VLM 执行器（单线程，因为 GPU 推理不能并行）
        self._vlm_executor: Optional[ThreadPoolExecutor] = None
        
        # 待处理的异步任务：person_id -> AsyncVLMTask
        self._pending_tasks: Dict[int, AsyncVLMTask] = {}
        self._task_lock = threading.Lock()
    
    def _init_detector(self) -> None:
        """初始化检测器"""
        if self._detector is None:
            self._detector = PersonDetector(
                model_path=self.config.yolo_model_path,
                confidence=self.config.yolo_confidence,
                iou_threshold=self.config.yolo_iou_threshold,
                device=self.config.device
            )
    
    def _init_tracker(self) -> None:
        """初始化跟踪器"""
        if self._tracker is None:
            # 构建 ReID 模型路径
            reid_weights = self.config.reid_weights
            if not reid_weights.startswith("/") and not reid_weights.startswith("models/"):
                reid_weights = f"models/{reid_weights}"
            
            self._tracker = PersonTracker(
                tracker_type=self.config.tracker_type,
                reid_weights=reid_weights,
                track_thresh=self.config.track_thresh,
                track_buffer=self.config.track_buffer,
                match_thresh=self.config.match_thresh,
                device=self.config.device
            )
            
            # 打印跟踪器信息
            tracker_info = self._tracker.get_tracker_info()
            logger.info(f"跟踪器初始化: {tracker_info}")
    
    def _init_analyzer(self) -> None:
        """初始化行为分析器（使用全局单例，避免重复加载模型）"""
        if self._analyzer is None:
            # 使用全局 ModelManager 获取共享的 analyzer 实例
            model_manager = get_model_manager()
            self._analyzer = model_manager.get_analyzer(
                model_type=self.config.vlm_model_type,
                model_name=self.config.vlm_model_name,
                device=self.config.device,
                max_new_tokens=self.config.vlm_max_tokens,
                temperature=self.config.vlm_temperature
            )
            logger.info("使用全局共享的 BehaviorAnalyzer 实例")
        
        # 初始化异步执行器
        if self._vlm_executor is None:
            self._vlm_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="vlm")
    
    def _should_analyze(self, frame_idx: int, fps: float) -> bool:
        """判断当前帧是否需要进行 VLM 分析"""
        if fps <= 0:
            return frame_idx == 0
        
        frame_interval = int(fps * self._sample_interval)
        if frame_interval <= 0:
            frame_interval = 1
        
        return frame_idx % frame_interval == 0
    
    def _submit_vlm_task(self, person_id: int, person_image) -> None:
        """提交异步 VLM 分析任务"""
        with self._task_lock:
            # 如果该人员已有待处理任务，跳过
            if person_id in self._pending_tasks:
                return
            
            future = self._vlm_executor.submit(self._analyzer.analyze, person_image)
            self._pending_tasks[person_id] = AsyncVLMTask(
                person_id=person_id,
                future=future,
                submit_time=time.time()
            )
    
    def _collect_vlm_results(self) -> Dict[int, BehaviorResult]:
        """收集已完成的 VLM 结果（非阻塞）"""
        results = {}
        completed = []
        
        with self._task_lock:
            for person_id, task in self._pending_tasks.items():
                if task.future.done():
                    try:
                        result = task.future.result(timeout=0)
                        results[person_id] = result
                        elapsed = time.time() - task.submit_time
                        logger.info(f"VLM 任务完成: person_id={person_id}, 行为={result.behavior_type}, 耗时={elapsed*1000:.1f}ms")
                    except Exception as e:
                        logger.error(f"VLM 任务失败: person_id={person_id}, error={e}")
                    completed.append(person_id)
            
            # 移除已完成的任务
            for person_id in completed:
                del self._pending_tasks[person_id]
        
        return results
    
    def _check_alert(self, person_id: int, behavior: str, timestamp: float) -> Optional[AlertInfo]:
        """检查是否需要触发告警"""
        if person_id not in self._behavior_trackers:
            self._behavior_trackers[person_id] = BehaviorTracker()
        
        tracker = self._behavior_trackers[person_id]
        should_alert = tracker.update(behavior, timestamp)
        
        if should_alert:
            message_template = ALERT_MESSAGES.get(behavior, "ID-{person_id} 异常行为持续 {duration:.1f} 秒")
            alert = AlertInfo(
                person_id=person_id,
                alert_type=behavior,
                duration=tracker.duration,
                start_time=tracker.behavior_start_time,
                message=message_template.format(person_id=person_id, duration=tracker.duration)
            )
            return alert
        
        return None
    
    def _get_behavior_duration(self, person_id: int) -> float:
        """获取指定人员当前行为的持续时间"""
        if person_id in self._behavior_trackers:
            return self._behavior_trackers[person_id].duration
        return 0.0
    
    def process_video(self, video_path: str) -> DetectionResponse:
        """
        处理视频文件。
        
        Args:
            video_path: 视频文件路径
            
        Returns:
            DetectionResponse 对象（只包含 VLM 分析帧的结果）
        """
        task_id = str(uuid.uuid4())[:8]
        
        # 初始化组件
        self._init_detector()
        self._init_tracker()
        self._init_analyzer()
        
        # 预加载 VLM 模型，避免第一帧等待
        if not self._analyzer.is_loaded():
            logger.info("预加载 VLM 模型...")
            self._analyzer._backend.load_model()
            logger.info("VLM 模型预加载完成")
        
        # 重置状态
        self._tracker.reset()
        self._behavior_cache.clear()
        self._behavior_trackers.clear()
        self._alerts.clear()
        
        with self._task_lock:
            self._pending_tasks.clear()
        
        results: List[FrameResult] = []
        summary: Dict[int, str] = {}
        
        with VideoReader(video_path) as reader:
            fps = reader.get_fps()
            total_frames = reader.get_total_frames()
            
            logger.info(f"开始处理视频: {video_path}, 总帧数: {total_frames}, FPS: {fps}")
            
            for frame in reader:
                # 判断是否是 VLM 分析帧
                is_vlm_frame = self._should_analyze(frame.frame_idx, fps)
                
                frame_result = self.process_frame(
                    frame.image,
                    frame.frame_idx,
                    frame.timestamp,
                    fps
                )
                
                # 只保存 VLM 分析帧的结果（不阻塞等待 VLM 完成）
                if is_vlm_frame and frame_result.persons:
                    # 使用当前缓存的行为结果（可能来自前几帧的 VLM 分析）
                    for person in frame_result.persons:
                        if person.person_id in self._behavior_cache:
                            cached = self._behavior_cache[person.person_id]
                            person.behavior = BehaviorResult(
                                behavior_type=cached.behavior_type,
                                confidence=cached.confidence,
                                description_cn=self._analyzer.generate_description(
                                    person.person_id, cached.behavior_type
                                )
                            )
                    
                    results.append(frame_result)
                    
                    for person in frame_result.persons:
                        summary[person.person_id] = person.behavior.description_cn
                
                if frame.frame_idx % 100 == 0:
                    logger.info(f"处理进度: {frame.frame_idx}/{total_frames}")
        
        # 等待所有 VLM 任务完成
        self._wait_pending_tasks()
        
        # 生成最终描述
        for person_id in summary:
            if person_id in self._behavior_cache:
                behavior = self._behavior_cache[person_id]
                summary[person_id] = self._analyzer.generate_description(
                    person_id, behavior.behavior_type
                )
        
        response = DetectionResponse(
            task_id=task_id,
            video_path=video_path,
            total_frames=total_frames,
            fps=fps,
            results=results,
            summary=summary
        )
        
        # 添加告警信息到响应（通过扩展字段）
        if self._alerts:
            logger.info(f"检测到 {len(self._alerts)} 个告警")
        
        return response
    
    def _wait_current_frame_tasks(self, persons: List[PersonResult], timeout: float = 10.0) -> None:
        """等待当前帧相关人员的 VLM 任务完成"""
        person_ids = {p.person_id for p in persons}
        start = time.time()
        
        while time.time() - start < timeout:
            # 检查是否所有相关任务都完成了
            with self._task_lock:
                pending_for_frame = [pid for pid in person_ids if pid in self._pending_tasks]
                if not pending_for_frame:
                    break
            
            # 收集已完成的结果
            results = self._collect_vlm_results()
            for person_id, result in results.items():
                self._behavior_cache[person_id] = result
            
            time.sleep(0.05)  # 短暂等待
    
    def _wait_pending_tasks(self, timeout: float = 5.0) -> None:
        """等待所有待处理的 VLM 任务完成"""
        start = time.time()
        while time.time() - start < timeout:
            with self._task_lock:
                if not self._pending_tasks:
                    break
            
            # 收集结果
            results = self._collect_vlm_results()
            for person_id, result in results.items():
                self._behavior_cache[person_id] = result
            
            time.sleep(0.1)
    
    def process_frame(
        self,
        frame_image,
        frame_idx: int,
        timestamp: float,
        fps: float
    ) -> FrameResult:
        """
        处理单帧图像。
        
        Args:
            frame_image: 图像数组
            frame_idx: 帧索引
            timestamp: 时间戳
            fps: 视频帧率
            
        Returns:
            FrameResult 对象
        """
        persons: List[PersonResult] = []
        
        # 1. 收集已完成的异步 VLM 结果（非阻塞）
        vlm_results = self._collect_vlm_results()
        for person_id, result in vlm_results.items():
            self._behavior_cache[person_id] = result
            
            # 检查告警
            alert = self._check_alert(person_id, result.behavior_type, timestamp)
            if alert:
                self._alerts.append(alert)
                logger.warning(f"⚠️ 告警: {alert.message}")
                if self._alert_callback:
                    self._alert_callback(alert)
        
        # 2. YOLO 检测（每帧都执行）
        t0 = time.perf_counter()
        detections = self._detector.detect(frame_image)
        t_yolo = time.perf_counter() - t0
        
        # 3. 跟踪更新（传递帧图像用于ReID特征提取）
        t0 = time.perf_counter()
        tracked_persons = self._tracker.update(detections, frame_image)
        t_track = time.perf_counter() - t0
        
        # 4. 判断是否需要提交 VLM 分析
        should_analyze = self._should_analyze(frame_idx, fps)
        
        # 5. 处理每个跟踪到的人员
        for tracked in tracked_persons:
            person_image = crop_person_image(
                frame_image,
                tracked.bbox,
                padding=0.1
            )
            
            # 提交异步 VLM 任务（非阻塞）
            if should_analyze and person_image is not None:
                self._submit_vlm_task(tracked.person_id, person_image)
            
            # 使用缓存的行为结果
            behavior = self._behavior_cache.get(
                tracked.person_id,
                BehaviorResult(
                    behavior_type="unknown",
                    confidence=0.0,
                    description_cn="等待分析"
                )
            )
            
            # 更新行为持续时间跟踪
            if behavior.behavior_type != "unknown":
                alert = self._check_alert(tracked.person_id, behavior.behavior_type, timestamp)
                if alert:
                    self._alerts.append(alert)
                    logger.warning(f"⚠️ 告警: {alert.message}")
                    if self._alert_callback:
                        self._alert_callback(alert)
            
            # 生成描述（包含持续时间信息）
            duration = self._get_behavior_duration(tracked.person_id)
            if behavior.behavior_type in ALERT_THRESHOLDS and duration > 0:
                description = f"{self._analyzer.generate_description(tracked.person_id, behavior.behavior_type)} (持续 {duration:.1f}s)"
            else:
                description = self._analyzer.generate_description(
                    tracked.person_id,
                    behavior.behavior_type
                )
            behavior.description_cn = description
            
            persons.append(PersonResult(
                person_id=tracked.person_id,
                bbox=tracked.bbox,
                behavior=behavior
            ))
        
        # 打印耗时统计
        if should_analyze:
            pending_count = len(self._pending_tasks)
            logger.info(
                f"帧 {frame_idx} 耗时: YOLO={t_yolo*1000:.1f}ms, "
                f"跟踪={t_track*1000:.1f}ms, "
                f"待处理VLM任务={pending_count}"
            )
        
        return FrameResult(
            frame_idx=frame_idx,
            timestamp=timestamp,
            persons=persons
        )
    
    def get_alerts(self) -> List[AlertInfo]:
        """获取所有告警"""
        return self._alerts.copy()
    
    def get_yolo_frame_count(self, total_frames: int) -> int:
        """获取 YOLO 检测的帧数（应等于总帧数）"""
        return total_frames
    
    def get_vlm_frame_count(self, total_frames: int, fps: float) -> int:
        """获取 VLM 分析的帧数"""
        if fps <= 0:
            return 1
        frame_interval = int(fps * self._sample_interval)
        if frame_interval <= 0:
            frame_interval = 1
        return (total_frames + frame_interval - 1) // frame_interval
    
    def shutdown(self) -> None:
        """关闭流水线，释放资源（不释放共享的 VLM 模型）"""
        if self._vlm_executor:
            self._vlm_executor.shutdown(wait=True)
            self._vlm_executor = None
        
        # 注意：不释放 self._analyzer，因为它是全局共享的
        # 如果需要释放模型，应该调用 get_model_manager().shutdown()
