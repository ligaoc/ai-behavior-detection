"""
Person Tracker module using BoxMOT with ReID support.
Supports multiple tracking algorithms: BoTSORT, DeepOCSORT, ByteTrack, etc.
"""
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
from pathlib import Path
import logging
import numpy as np

from src.models import Detection, TrackedPerson

logger = logging.getLogger(__name__)


# 支持的跟踪算法
SUPPORTED_TRACKERS = {
    "botsort": "BoTSORT - 最佳综合效果，支持ReID",
    "deepocsort": "DeepOCSORT - 深度外观特征，高精度",
    "strongsort": "StrongSORT - 稳定可靠",
    "ocsort": "OCSORT - 仅运动，高速",
    "bytetrack": "ByteTrack - 仅运动，最快",
    "hybridsort": "HybridSORT - 混合方法",
    "boosttrack": "BoostTrack - 最高IDF1",
}

# 默认 ReID 模型
DEFAULT_REID_MODEL = "osnet_x0_25_msmt17.pt"


class PersonTracker:
    """
    人员跟踪器，使用 BoxMOT 库实现高精度多目标跟踪。
    
    特性：
    - 支持多种SOTA跟踪算法
    - ReID外观特征匹配，大幅减少ID切换
    - 场景切换和遮挡后能重新识别同一人
    
    Usage:
        tracker = PersonTracker(tracker_type="botsort")
        for frame_detections in all_detections:
            tracked_persons = tracker.update(frame_detections, frame_image)
    """
    
    def __init__(
        self,
        tracker_type: str = "botsort",
        reid_weights: Optional[str] = None,
        track_thresh: float = 0.5,
        track_buffer: int = 30,
        match_thresh: float = 0.8,
        device: str = "cuda",
        half: bool = False
    ):
        """
        初始化跟踪器。
        
        Args:
            tracker_type: 跟踪算法类型 (botsort, deepocsort, strongsort, etc.)
            reid_weights: ReID模型权重路径，None则使用默认模型
            track_thresh: 跟踪置信度阈值
            track_buffer: 跟踪缓冲帧数（丢失后保留的帧数）
            match_thresh: 匹配阈值
            device: 设备 (cuda/cpu)
            half: 是否使用半精度
        """
        self.tracker_type = tracker_type.lower()
        self.track_thresh = track_thresh
        self.track_buffer = track_buffer
        self.match_thresh = match_thresh
        self.half = half
        
        # BoxMOT 需要使用 device=0 而不是 device=cuda
        if device == "cuda":
            self.device = 0  # 使用第一个 GPU
        elif device == "cpu":
            self.device = "cpu"
        else:
            self.device = device
        
        # ReID 模型路径
        if reid_weights:
            self.reid_weights = Path(reid_weights)
        else:
            # 使用默认 ReID 模型
            self.reid_weights = Path("models") / DEFAULT_REID_MODEL
        
        self._tracker = None
        self._frame_count: int = 0
        self._use_boxmot = True
        
        # 尝试初始化 BoxMOT
        self._init_tracker()
    
    def _init_tracker(self) -> None:
        """初始化 BoxMOT 跟踪器"""
        try:
            # 动态导入 BoxMOT
            if self.tracker_type == "botsort":
                from boxmot import BotSort
                self._tracker = BotSort(
                    reid_weights=self.reid_weights,
                    device=self.device,
                    half=self.half,
                    track_high_thresh=self.track_thresh,
                    track_low_thresh=self.track_thresh * 0.2,
                    new_track_thresh=self.track_thresh,
                    track_buffer=self.track_buffer,
                    match_thresh=self.match_thresh,
                )
            elif self.tracker_type == "deepocsort":
                from boxmot import DeepOcSort
                self._tracker = DeepOcSort(
                    reid_weights=self.reid_weights,
                    device=self.device,
                    half=self.half,
                    det_thresh=self.track_thresh,
                    max_age=self.track_buffer,
                    iou_threshold=self.match_thresh,
                )
            elif self.tracker_type == "strongsort":
                from boxmot import StrongSort
                self._tracker = StrongSort(
                    reid_weights=self.reid_weights,
                    device=self.device,
                    half=self.half,
                    max_age=self.track_buffer,
                    max_iou_dist=1 - self.match_thresh,
                )
            elif self.tracker_type == "ocsort":
                from boxmot import OcSort
                self._tracker = OcSort(
                    det_thresh=self.track_thresh,
                    max_age=self.track_buffer,
                    iou_threshold=self.match_thresh,
                )
            elif self.tracker_type == "bytetrack":
                from boxmot import ByteTrack
                self._tracker = ByteTrack(
                    track_thresh=self.track_thresh,
                    track_buffer=self.track_buffer,
                    match_thresh=self.match_thresh,
                )
            elif self.tracker_type == "hybridsort":
                from boxmot import HybridSort
                self._tracker = HybridSort(
                    reid_weights=self.reid_weights,
                    device=self.device,
                    half=self.half,
                    det_thresh=self.track_thresh,
                    max_age=self.track_buffer,
                )
            elif self.tracker_type == "boosttrack":
                from boxmot import BoostTrack
                self._tracker = BoostTrack(
                    reid_weights=self.reid_weights,
                    device=self.device,
                    half=self.half,
                )
            else:
                logger.warning(f"未知跟踪器类型: {self.tracker_type}，使用 BotSort")
                from boxmot import BotSort
                self._tracker = BotSort(
                    reid_weights=self.reid_weights,
                    device=self.device,
                    half=self.half,
                )
            
            logger.info(f"BoxMOT 跟踪器初始化成功: {self.tracker_type}")
            logger.info(f"ReID 模型: {self.reid_weights}")
            
        except ImportError as e:
            logger.warning(f"BoxMOT 导入失败: {e}，将使用简化版跟踪器")
            self._use_boxmot = False
            self._init_simple_tracker()
        except Exception as e:
            logger.warning(f"BoxMOT 初始化失败: {e}，将使用简化版跟踪器")
            self._use_boxmot = False
            self._init_simple_tracker()
    
    def _init_simple_tracker(self) -> None:
        """初始化简化版跟踪器（后备方案）"""
        self._simple_tracks: Dict[int, dict] = {}
        self._next_id: int = 1
        logger.info("使用简化版 IOU 跟踪器")
    
    def update(
        self,
        detections: List[Detection],
        frame_image: Optional[np.ndarray] = None
    ) -> List[TrackedPerson]:
        """
        更新跟踪状态。
        
        Args:
            detections: 当前帧的检测结果
            frame_image: 当前帧图像（BoxMOT需要用于ReID特征提取）
            
        Returns:
            TrackedPerson 列表
        """
        self._frame_count += 1
        
        if self._use_boxmot and self._tracker is not None:
            return self._update_boxmot(detections, frame_image)
        else:
            return self._update_simple(detections)
    
    def _update_boxmot(
        self,
        detections: List[Detection],
        frame_image: Optional[np.ndarray]
    ) -> List[TrackedPerson]:
        """使用 BoxMOT 更新跟踪"""
        tracked_persons: List[TrackedPerson] = []
        
        if not detections:
            # 空检测，仍需更新跟踪器状态
            if frame_image is not None:
                empty_dets = np.empty((0, 6))
                self._tracker.update(empty_dets, frame_image)
            return tracked_persons
        
        if frame_image is None:
            logger.warning("BoxMOT 需要帧图像进行 ReID 特征提取")
            return tracked_persons
        
        # 转换检测格式: [x1, y1, x2, y2, conf, cls]
        dets_array = np.array([
            [d.bbox[0], d.bbox[1], d.bbox[2], d.bbox[3], d.confidence, d.class_id]
            for d in detections
        ], dtype=np.float32)
        
        # BoxMOT 更新
        # 输出格式: [x1, y1, x2, y2, id, conf, cls, ind]
        tracks = self._tracker.update(dets_array, frame_image)
        
        if len(tracks) == 0:
            return tracked_persons
        
        # 转换为 TrackedPerson
        for track in tracks:
            x1, y1, x2, y2, track_id, conf, cls, _ = track
            
            tracked_persons.append(TrackedPerson(
                person_id=int(track_id),
                bbox=(int(x1), int(y1), int(x2), int(y2)),
                confidence=float(conf),
                is_new=False  # BoxMOT 不直接提供此信息
            ))
        
        return tracked_persons
    
    def _update_simple(self, detections: List[Detection]) -> List[TrackedPerson]:
        """简化版 IOU 跟踪（后备方案）"""
        tracked_persons: List[TrackedPerson] = []
        
        # 过滤低置信度检测
        valid_dets = [d for d in detections if d.confidence >= self.track_thresh]
        
        if not valid_dets:
            # 更新所有跟踪目标的 age
            for track_id in list(self._simple_tracks.keys()):
                self._simple_tracks[track_id]["age"] += 1
                if self._simple_tracks[track_id]["age"] > self.track_buffer:
                    del self._simple_tracks[track_id]
            return tracked_persons
        
        # 计算 IOU 矩阵
        active_tracks = list(self._simple_tracks.items())
        matched_det_indices = set()
        matched_track_ids = set()
        
        if active_tracks:
            for det_idx, det in enumerate(valid_dets):
                best_iou = self.match_thresh
                best_track_id = None
                
                for track_id, track in active_tracks:
                    if track_id in matched_track_ids:
                        continue
                    iou = self._compute_iou(det.bbox, track["bbox"])
                    if iou > best_iou:
                        best_iou = iou
                        best_track_id = track_id
                
                if best_track_id is not None:
                    # 匹配成功
                    self._simple_tracks[best_track_id]["bbox"] = det.bbox
                    self._simple_tracks[best_track_id]["confidence"] = det.confidence
                    self._simple_tracks[best_track_id]["age"] = 0
                    
                    tracked_persons.append(TrackedPerson(
                        person_id=best_track_id,
                        bbox=det.bbox,
                        confidence=det.confidence,
                        is_new=False
                    ))
                    
                    matched_det_indices.add(det_idx)
                    matched_track_ids.add(best_track_id)
        
        # 未匹配的检测 -> 新目标
        for det_idx, det in enumerate(valid_dets):
            if det_idx not in matched_det_indices:
                new_id = self._next_id
                self._simple_tracks[new_id] = {
                    "bbox": det.bbox,
                    "confidence": det.confidence,
                    "age": 0
                }
                
                tracked_persons.append(TrackedPerson(
                    person_id=new_id,
                    bbox=det.bbox,
                    confidence=det.confidence,
                    is_new=True
                ))
                
                self._next_id += 1
        
        # 更新未匹配的跟踪目标
        for track_id, track in active_tracks:
            if track_id not in matched_track_ids:
                track["age"] += 1
        
        # 清理过期跟踪
        expired = [tid for tid, t in self._simple_tracks.items() if t["age"] > self.track_buffer]
        for tid in expired:
            del self._simple_tracks[tid]
        
        return tracked_persons
    
    def _compute_iou(
        self,
        box1: Tuple[int, int, int, int],
        box2: Tuple[int, int, int, int]
    ) -> float:
        """计算两个边界框的 IOU"""
        x1_1, y1_1, x2_1, y2_1 = box1
        x1_2, y1_2, x2_2, y2_2 = box2
        
        xi1 = max(x1_1, x1_2)
        yi1 = max(y1_1, y1_2)
        xi2 = min(x2_1, x2_2)
        yi2 = min(y2_1, y2_2)
        
        if xi2 <= xi1 or yi2 <= yi1:
            return 0.0
        
        inter_area = (xi2 - xi1) * (yi2 - yi1)
        area1 = (x2_1 - x1_1) * (y2_1 - y1_1)
        area2 = (x2_2 - x1_2) * (y2_2 - y1_2)
        union_area = area1 + area2 - inter_area
        
        if union_area <= 0:
            return 0.0
        
        return inter_area / union_area
    
    def reset(self) -> None:
        """重置跟踪器状态"""
        if self._use_boxmot and self._tracker is not None:
            # BoxMOT 跟踪器重置
            self._tracker.reset()
        else:
            self._simple_tracks.clear()
            self._next_id = 1
        
        self._frame_count = 0
    
    def get_active_track_count(self) -> int:
        """获取活跃跟踪目标数量"""
        if self._use_boxmot and self._tracker is not None:
            # BoxMOT 没有直接的方法，返回估计值
            return len(getattr(self._tracker, 'active_tracks', []))
        else:
            return len(self._simple_tracks)
    
    def get_tracker_info(self) -> Dict:
        """获取跟踪器信息"""
        return {
            "type": self.tracker_type,
            "use_boxmot": self._use_boxmot,
            "reid_weights": str(self.reid_weights) if self._use_boxmot else None,
            "device": self.device,
            "track_thresh": self.track_thresh,
            "track_buffer": self.track_buffer,
            "match_thresh": self.match_thresh,
        }
