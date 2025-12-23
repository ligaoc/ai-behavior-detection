"""
Person Tracker module using ByteTrack algorithm.
"""
from typing import List, Dict, Set, Tuple, Optional
from dataclasses import dataclass
import numpy as np

from src.models import Detection, TrackedPerson


@dataclass
class TrackState:
    """跟踪状态"""
    person_id: int
    bbox: Tuple[int, int, int, int]
    confidence: float
    age: int = 0  # 连续未匹配的帧数
    hits: int = 1  # 总匹配次数


class PersonTracker:
    """
    人员跟踪器，使用简化的 ByteTrack 算法维护人员 ID 的连续性。
    
    Usage:
        tracker = PersonTracker()
        for frame_detections in all_detections:
            tracked_persons = tracker.update(frame_detections)
    """
    
    def __init__(
        self,
        track_thresh: float = 0.5,
        track_buffer: int = 30,
        match_thresh: float = 0.8
    ):
        """
        初始化跟踪器。
        
        Args:
            track_thresh: 跟踪置信度阈值
            track_buffer: 跟踪缓冲帧数（丢失后保留的帧数）
            match_thresh: 匹配 IOU 阈值
        """
        self.track_thresh = track_thresh
        self.track_buffer = track_buffer
        self.match_thresh = match_thresh
        
        self._tracks: Dict[int, TrackState] = {}
        self._next_id: int = 1
        self._frame_count: int = 0
    
    def _compute_iou(
        self,
        box1: Tuple[int, int, int, int],
        box2: Tuple[int, int, int, int]
    ) -> float:
        """计算两个边界框的 IOU"""
        x1_1, y1_1, x2_1, y2_1 = box1
        x1_2, y1_2, x2_2, y2_2 = box2
        
        # 计算交集
        xi1 = max(x1_1, x1_2)
        yi1 = max(y1_1, y1_2)
        xi2 = min(x2_1, x2_2)
        yi2 = min(y2_1, y2_2)
        
        if xi2 <= xi1 or yi2 <= yi1:
            return 0.0
        
        inter_area = (xi2 - xi1) * (yi2 - yi1)
        
        # 计算并集
        area1 = (x2_1 - x1_1) * (y2_1 - y1_1)
        area2 = (x2_2 - x1_2) * (y2_2 - y1_2)
        union_area = area1 + area2 - inter_area
        
        if union_area <= 0:
            return 0.0
        
        return inter_area / union_area
    
    def _compute_iou_matrix(
        self,
        detections: List[Detection],
        tracks: List[TrackState]
    ) -> np.ndarray:
        """计算检测结果与跟踪目标之间的 IOU 矩阵"""
        n_det = len(detections)
        n_track = len(tracks)
        
        if n_det == 0 or n_track == 0:
            return np.zeros((n_det, n_track))
        
        iou_matrix = np.zeros((n_det, n_track))
        for i, det in enumerate(detections):
            for j, track in enumerate(tracks):
                iou_matrix[i, j] = self._compute_iou(det.bbox, track.bbox)
        
        return iou_matrix
    
    def _hungarian_match(
        self,
        iou_matrix: np.ndarray,
        threshold: float
    ) -> List[Tuple[int, int]]:
        """
        使用贪心算法进行匹配（简化版 Hungarian）。
        
        Returns:
            匹配对列表 [(detection_idx, track_idx), ...]
        """
        matches = []
        n_det, n_track = iou_matrix.shape
        
        if n_det == 0 or n_track == 0:
            return matches
        
        # 贪心匹配：每次选择 IOU 最大的配对
        used_det: Set[int] = set()
        used_track: Set[int] = set()
        
        while True:
            # 找到最大 IOU
            max_iou = threshold
            best_det, best_track = -1, -1
            
            for i in range(n_det):
                if i in used_det:
                    continue
                for j in range(n_track):
                    if j in used_track:
                        continue
                    if iou_matrix[i, j] > max_iou:
                        max_iou = iou_matrix[i, j]
                        best_det, best_track = i, j
            
            if best_det < 0:
                break
            
            matches.append((best_det, best_track))
            used_det.add(best_det)
            used_track.add(best_track)
        
        return matches
    
    def update(self, detections: List[Detection]) -> List[TrackedPerson]:
        """
        更新跟踪状态。
        
        Args:
            detections: 当前帧的检测结果
            
        Returns:
            TrackedPerson 列表
        """
        self._frame_count += 1
        tracked_persons: List[TrackedPerson] = []
        
        # 过滤低置信度检测
        high_conf_dets = [d for d in detections if d.confidence >= self.track_thresh]
        low_conf_dets = [d for d in detections if d.confidence < self.track_thresh]
        
        # 获取活跃的跟踪目标
        active_tracks = list(self._tracks.values())
        
        # 第一阶段：高置信度检测与所有跟踪目标匹配
        if high_conf_dets and active_tracks:
            iou_matrix = self._compute_iou_matrix(high_conf_dets, active_tracks)
            matches = self._hungarian_match(iou_matrix, self.match_thresh)
            
            matched_det_indices: Set[int] = set()
            matched_track_ids: Set[int] = set()
            
            for det_idx, track_idx in matches:
                det = high_conf_dets[det_idx]
                track = active_tracks[track_idx]
                
                # 更新跟踪状态
                track.bbox = det.bbox
                track.confidence = det.confidence
                track.age = 0
                track.hits += 1
                
                tracked_persons.append(TrackedPerson(
                    person_id=track.person_id,
                    bbox=track.bbox,
                    confidence=track.confidence,
                    is_new=False
                ))
                
                matched_det_indices.add(det_idx)
                matched_track_ids.add(track.person_id)
            
            # 未匹配的高置信度检测 -> 新目标
            for i, det in enumerate(high_conf_dets):
                if i not in matched_det_indices:
                    new_track = TrackState(
                        person_id=self._next_id,
                        bbox=det.bbox,
                        confidence=det.confidence
                    )
                    self._tracks[self._next_id] = new_track
                    
                    tracked_persons.append(TrackedPerson(
                        person_id=self._next_id,
                        bbox=det.bbox,
                        confidence=det.confidence,
                        is_new=True
                    ))
                    
                    self._next_id += 1
            
            # 更新未匹配的跟踪目标
            for track in active_tracks:
                if track.person_id not in matched_track_ids:
                    track.age += 1
        
        elif high_conf_dets:
            # 没有活跃跟踪目标，所有检测都是新目标
            for det in high_conf_dets:
                new_track = TrackState(
                    person_id=self._next_id,
                    bbox=det.bbox,
                    confidence=det.confidence
                )
                self._tracks[self._next_id] = new_track
                
                tracked_persons.append(TrackedPerson(
                    person_id=self._next_id,
                    bbox=det.bbox,
                    confidence=det.confidence,
                    is_new=True
                ))
                
                self._next_id += 1
        
        else:
            # 没有高置信度检测，更新所有跟踪目标的 age
            for track in active_tracks:
                track.age += 1
        
        # 第二阶段：低置信度检测与未匹配的跟踪目标匹配
        unmatched_tracks = [t for t in self._tracks.values() 
                          if t.person_id not in {p.person_id for p in tracked_persons}]
        
        if low_conf_dets and unmatched_tracks:
            iou_matrix = self._compute_iou_matrix(low_conf_dets, unmatched_tracks)
            matches = self._hungarian_match(iou_matrix, self.match_thresh)
            
            for det_idx, track_idx in matches:
                det = low_conf_dets[det_idx]
                track = unmatched_tracks[track_idx]
                
                track.bbox = det.bbox
                track.confidence = det.confidence
                track.age = 0
                track.hits += 1
                
                tracked_persons.append(TrackedPerson(
                    person_id=track.person_id,
                    bbox=track.bbox,
                    confidence=track.confidence,
                    is_new=False
                ))
        
        # 清理过期的跟踪目标
        expired_ids = [
            track_id for track_id, track in self._tracks.items()
            if track.age > self.track_buffer
        ]
        for track_id in expired_ids:
            del self._tracks[track_id]
        
        return tracked_persons
    
    def reset(self) -> None:
        """重置跟踪器状态"""
        self._tracks.clear()
        self._next_id = 1
        self._frame_count = 0
    
    def get_active_track_count(self) -> int:
        """获取活跃跟踪目标数量"""
        return len(self._tracks)
    
    def get_all_track_ids(self) -> List[int]:
        """获取所有跟踪目标 ID"""
        return list(self._tracks.keys())
