"""
Snapshot Manager - 抓拍图片管理器
实现违规行为的视频帧截取、标注和存储功能。
"""
import logging
import os
import uuid
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from threading import Lock

import cv2
import numpy as np


logger = logging.getLogger(__name__)


# 行为类型到中文标签的映射
BEHAVIOR_LABELS = {
    "using_phone": "玩手机",
    "sleeping": "睡觉",
    "normal": "正常",
    "unknown": "未知",
}

# 违规行为颜色（BGR格式）
VIOLATION_COLOR = (0, 0, 255)  # 红色
NORMAL_COLOR = (0, 255, 0)    # 绿色
TEXT_COLOR = (255, 255, 255)  # 白色
TEXT_BG_COLOR = (0, 0, 0)     # 黑色背景


@dataclass
class SnapshotRecord:
    """抓拍记录"""
    snapshot_id: str
    session_id: str
    person_id: int
    alert_type: str
    timestamp: float
    image_path: str
    bbox: List[int]
    created_at: datetime = field(default_factory=datetime.utcnow)
    
    def to_dict(self) -> dict:
        return {
            "snapshot_id": self.snapshot_id,
            "session_id": self.session_id,
            "person_id": self.person_id,
            "alert_type": self.alert_type,
            "timestamp": self.timestamp,
            "image_path": self.image_path,
            "bbox": self.bbox,
            "created_at": self.created_at.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
        }


class SnapshotManager:
    """
    抓拍图片管理器
    
    功能：
    - 截取视频帧并保存为图片
    - 在图片上绘制边界框和违规标注
    - 生成唯一的 snapshot_id 和存储路径
    - 管理抓拍记录的增删查
    
    Usage:
        manager = SnapshotManager(storage_path="./snapshots")
        
        # 抓拍
        record = manager.capture(
            frame=frame_image,
            session_id="sess_xxx",
            person_id=1,
            alert_type="using_phone",
            bbox=[100, 200, 300, 400],
            timestamp=10.5
        )
        
        # 获取图片
        image_data = manager.get_image(record.snapshot_id)
        
        # 删除抓拍
        manager.delete(record.snapshot_id)
    """
    
    def __init__(
        self,
        storage_path: str = "./snapshots",
        image_format: str = "jpg",
        image_quality: int = 90,
    ):
        """
        初始化抓拍管理器
        
        Args:
            storage_path: 图片存储根目录
            image_format: 图片格式 (jpg, png)
            image_quality: JPEG 图片质量 (1-100)
        """
        self._storage_path = Path(storage_path)
        self._image_format = image_format.lower()
        self._image_quality = image_quality
        
        # 确保存储目录存在
        self._storage_path.mkdir(parents=True, exist_ok=True)
        
        # 抓拍记录：snapshot_id -> SnapshotRecord
        self._records: Dict[str, SnapshotRecord] = {}
        self._lock = Lock()
        
        logger.info(f"抓拍管理器初始化完成，存储路径: {self._storage_path}")
    
    def _generate_snapshot_id(self) -> str:
        """生成唯一的抓拍ID"""
        return f"snap_{uuid.uuid4().hex[:12]}"
    
    def _get_storage_subdir(self, session_id: str) -> Path:
        """获取会话的存储子目录"""
        subdir = self._storage_path / session_id
        subdir.mkdir(parents=True, exist_ok=True)
        return subdir
    
    def _draw_annotation(
        self,
        frame: np.ndarray,
        bbox: List[int],
        person_id: int,
        alert_type: str,
    ) -> np.ndarray:
        """
        在图片上绘制边界框和标注
        
        Args:
            frame: 原始图片
            bbox: 边界框 [x1, y1, x2, y2]
            person_id: 人员ID
            alert_type: 告警类型
            
        Returns:
            标注后的图片
        """
        # 复制图片避免修改原图
        annotated = frame.copy()
        
        x1, y1, x2, y2 = bbox
        
        # 选择颜色
        is_violation = alert_type in ("using_phone", "sleeping")
        box_color = VIOLATION_COLOR if is_violation else NORMAL_COLOR
        
        # 绘制边界框
        cv2.rectangle(annotated, (x1, y1), (x2, y2), box_color, 2)
        
        # 准备标签文本
        behavior_label = BEHAVIOR_LABELS.get(alert_type, alert_type)
        label_text = f"ID-{person_id}: {behavior_label}"
        
        # 计算文本大小
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.6
        thickness = 2
        (text_width, text_height), baseline = cv2.getTextSize(
            label_text, font, font_scale, thickness
        )
        
        # 绘制文本背景
        text_x = x1
        text_y = y1 - 10 if y1 > 30 else y2 + text_height + 10
        
        cv2.rectangle(
            annotated,
            (text_x, text_y - text_height - 5),
            (text_x + text_width + 10, text_y + 5),
            TEXT_BG_COLOR,
            -1
        )
        
        # 绘制文本
        cv2.putText(
            annotated,
            label_text,
            (text_x + 5, text_y),
            font,
            font_scale,
            TEXT_COLOR,
            thickness
        )
        
        # 添加时间戳水印
        timestamp_text = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cv2.putText(
            annotated,
            timestamp_text,
            (10, annotated.shape[0] - 10),
            font,
            0.5,
            TEXT_COLOR,
            1
        )
        
        return annotated
    
    def capture(
        self,
        frame: np.ndarray,
        session_id: str,
        person_id: int,
        alert_type: str,
        bbox: List[int],
        timestamp: float,
        draw_annotation: bool = True,
    ) -> SnapshotRecord:
        """
        抓拍视频帧
        
        Args:
            frame: 视频帧图像 (BGR格式的numpy数组)
            session_id: 会话ID
            person_id: 人员ID
            alert_type: 告警类型
            bbox: 边界框 [x1, y1, x2, y2]
            timestamp: 视频时间戳
            draw_annotation: 是否绘制标注
            
        Returns:
            SnapshotRecord 抓拍记录
        """
        # 生成抓拍ID
        snapshot_id = self._generate_snapshot_id()
        
        # 获取存储目录
        storage_dir = self._get_storage_subdir(session_id)
        
        # 生成文件名
        filename = f"{snapshot_id}.{self._image_format}"
        image_path = storage_dir / filename
        
        # 绘制标注
        if draw_annotation:
            annotated_frame = self._draw_annotation(frame, bbox, person_id, alert_type)
        else:
            annotated_frame = frame
        
        # 保存图片
        if self._image_format == "jpg":
            encode_params = [cv2.IMWRITE_JPEG_QUALITY, self._image_quality]
        else:
            encode_params = []
        
        success = cv2.imwrite(str(image_path), annotated_frame, encode_params)
        
        if not success:
            raise IOError(f"保存抓拍图片失败: {image_path}")
        
        # 创建记录
        record = SnapshotRecord(
            snapshot_id=snapshot_id,
            session_id=session_id,
            person_id=person_id,
            alert_type=alert_type,
            timestamp=timestamp,
            image_path=str(image_path),
            bbox=bbox,
        )
        
        # 保存记录
        with self._lock:
            self._records[snapshot_id] = record
        
        logger.info(f"抓拍成功: {snapshot_id}, 类型: {alert_type}, 人员: {person_id}")
        return record
    
    def get_record(self, snapshot_id: str) -> Optional[SnapshotRecord]:
        """获取抓拍记录"""
        with self._lock:
            return self._records.get(snapshot_id)
    
    def get_image(self, snapshot_id: str) -> Optional[bytes]:
        """
        获取抓拍图片数据
        
        Args:
            snapshot_id: 抓拍ID
            
        Returns:
            图片二进制数据，如果不存在返回 None
        """
        record = self.get_record(snapshot_id)
        if record is None:
            return None
        
        image_path = Path(record.image_path)
        if not image_path.exists():
            logger.warning(f"抓拍图片文件不存在: {image_path}")
            return None
        
        with open(image_path, "rb") as f:
            return f.read()
    
    def get_image_path(self, snapshot_id: str) -> Optional[str]:
        """获取抓拍图片路径"""
        record = self.get_record(snapshot_id)
        if record is None:
            return None
        return record.image_path
    
    def delete(self, snapshot_id: str) -> bool:
        """
        删除抓拍记录和图片文件
        
        Args:
            snapshot_id: 抓拍ID
            
        Returns:
            是否删除成功
        """
        with self._lock:
            record = self._records.pop(snapshot_id, None)
        
        if record is None:
            return False
        
        # 删除图片文件
        image_path = Path(record.image_path)
        if image_path.exists():
            try:
                image_path.unlink()
                logger.info(f"删除抓拍图片: {image_path}")
            except Exception as e:
                logger.error(f"删除抓拍图片失败: {e}")
        
        logger.info(f"删除抓拍记录: {snapshot_id}")
        return True
    
    def list_records(
        self,
        session_id: Optional[str] = None,
        alert_type: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[SnapshotRecord]:
        """
        列出抓拍记录
        
        Args:
            session_id: 按会话ID筛选
            alert_type: 按告警类型筛选
            limit: 返回数量限制
            offset: 偏移量
            
        Returns:
            抓拍记录列表
        """
        with self._lock:
            records = list(self._records.values())
        
        # 筛选
        if session_id:
            records = [r for r in records if r.session_id == session_id]
        if alert_type:
            records = [r for r in records if r.alert_type == alert_type]
        
        # 按时间倒序排序
        records.sort(key=lambda r: r.created_at, reverse=True)
        
        # 分页
        return records[offset:offset + limit]
    
    def count_records(
        self,
        session_id: Optional[str] = None,
        alert_type: Optional[str] = None,
    ) -> int:
        """统计抓拍记录数量"""
        with self._lock:
            records = list(self._records.values())
        
        if session_id:
            records = [r for r in records if r.session_id == session_id]
        if alert_type:
            records = [r for r in records if r.alert_type == alert_type]
        
        return len(records)
    
    def cleanup_session(self, session_id: str) -> int:
        """
        清理指定会话的所有抓拍
        
        Args:
            session_id: 会话ID
            
        Returns:
            删除的记录数量
        """
        with self._lock:
            to_delete = [
                sid for sid, r in self._records.items()
                if r.session_id == session_id
            ]
        
        count = 0
        for snapshot_id in to_delete:
            if self.delete(snapshot_id):
                count += 1
        
        # 尝试删除会话目录
        session_dir = self._storage_path / session_id
        if session_dir.exists() and not any(session_dir.iterdir()):
            try:
                session_dir.rmdir()
                logger.info(f"删除空会话目录: {session_dir}")
            except Exception as e:
                logger.warning(f"删除会话目录失败: {e}")
        
        logger.info(f"清理会话 {session_id} 的抓拍记录: {count} 条")
        return count
    
    def get_storage_path(self) -> str:
        """获取存储根目录"""
        return str(self._storage_path)
    
    def exists(self, snapshot_id: str) -> bool:
        """检查抓拍记录是否存在"""
        with self._lock:
            return snapshot_id in self._records
