"""
Person Detector module using YOLO11.
"""
from typing import List, Optional
import numpy as np
from ultralytics import YOLO

from src.models import Detection, ErrorResponse, ErrorCodes


class PersonDetectorError(Exception):
    """人员检测错误"""
    def __init__(self, error_code: str, message: str):
        self.error_code = error_code
        self.message = message
        super().__init__(message)
    
    def to_error_response(self) -> ErrorResponse:
        return ErrorResponse(
            error_code=self.error_code,
            error_message=self.message
        )


class PersonDetector:
    """
    人员检测器，使用 YOLO11 检测视频帧中的人体。
    
    Usage:
        detector = PersonDetector("yolo11n.pt")
        detections = detector.detect(frame_image)
    """
    
    # COCO 数据集中 person 的类别 ID
    PERSON_CLASS_ID = 0
    
    def __init__(
        self,
        model_path: str = "yolo11n.pt",
        confidence: float = 0.5,
        iou_threshold: float = 0.45,
        device: str = "cuda"
    ):
        """
        初始化人员检测器。
        
        Args:
            model_path: YOLO 模型路径
            confidence: 置信度阈值
            iou_threshold: NMS IOU 阈值
            device: 运行设备 ("cuda" 或 "cpu")
        """
        self.model_path = model_path
        self.confidence = confidence
        self.iou_threshold = iou_threshold
        self.device = device
        self._model: Optional[YOLO] = None
        
        self._load_model()
    
    def _load_model(self) -> None:
        """加载 YOLO 模型"""
        try:
            self._model = YOLO(self.model_path)
            # 设置设备
            if self.device == "cuda":
                try:
                    import torch
                    if not torch.cuda.is_available():
                        self.device = "cpu"
                except ImportError:
                    self.device = "cpu"
        except Exception as e:
            raise PersonDetectorError(
                ErrorCodes.MODEL_LOAD_ERROR,
                f"无法加载 YOLO 模型: {self.model_path}, 错误: {str(e)}"
            )
    
    def detect(self, frame: np.ndarray) -> List[Detection]:
        """
        检测图像中的人体。
        
        Args:
            frame: BGR 格式的图像数组
            
        Returns:
            Detection 对象列表
        """
        if self._model is None:
            return []
        
        if frame is None or frame.size == 0:
            return []
        
        # 运行检测
        results = self._model(
            frame,
            conf=self.confidence,
            iou=self.iou_threshold,
            device=self.device,
            classes=[self.PERSON_CLASS_ID],  # 只检测人
            verbose=False
        )
        
        detections = []
        for result in results:
            if result.boxes is None:
                continue
            
            boxes = result.boxes
            for i in range(len(boxes)):
                # 获取边界框坐标
                xyxy = boxes.xyxy[i].cpu().numpy()
                x1, y1, x2, y2 = map(int, xyxy)
                
                # 获取置信度
                conf = float(boxes.conf[i].cpu().numpy())
                
                # 获取类别 ID
                cls_id = int(boxes.cls[i].cpu().numpy())
                
                # 只保留人体检测结果
                if cls_id == self.PERSON_CLASS_ID:
                    detection = Detection(
                        bbox=(x1, y1, x2, y2),
                        confidence=conf,
                        class_id=cls_id
                    )
                    # 验证检测结果有效性
                    if detection.is_valid():
                        detections.append(detection)
        
        return detections
    
    def detect_batch(self, frames: List[np.ndarray]) -> List[List[Detection]]:
        """
        批量检测多帧图像。
        
        Args:
            frames: 图像数组列表
            
        Returns:
            每帧的 Detection 列表
        """
        return [self.detect(frame) for frame in frames]
    
    def set_confidence(self, confidence: float) -> None:
        """设置置信度阈值"""
        self.confidence = max(0.0, min(1.0, confidence))
    
    def set_iou_threshold(self, iou_threshold: float) -> None:
        """设置 IOU 阈值"""
        self.iou_threshold = max(0.0, min(1.0, iou_threshold))
