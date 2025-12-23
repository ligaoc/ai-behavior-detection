"""
Video Reader module for reading local video files.
"""
import os
from typing import Iterator, Tuple, Optional
from dataclasses import dataclass
import cv2
import numpy as np

from src.models import ErrorResponse, ErrorCodes


# 支持的视频格式
SUPPORTED_FORMATS = {".mp4", ".avi", ".mov", ".mkv", ".wmv", ".flv"}


@dataclass
class Frame:
    """视频帧数据"""
    image: np.ndarray  # BGR 格式图像
    frame_idx: int
    timestamp: float  # 秒


class VideoReaderError(Exception):
    """视频读取错误"""
    def __init__(self, error_code: str, message: str):
        self.error_code = error_code
        self.message = message
        super().__init__(message)
    
    def to_error_response(self) -> ErrorResponse:
        return ErrorResponse(
            error_code=self.error_code,
            error_message=self.message
        )


class VideoReader:
    """
    视频读取器，支持读取本地视频文件并逐帧迭代。
    
    Usage:
        reader = VideoReader("video.mp4")
        for frame in reader:
            process(frame.image)
        reader.release()
    
    Or with context manager:
        with VideoReader("video.mp4") as reader:
            for frame in reader:
                process(frame.image)
    """
    
    def __init__(self, video_path: str):
        """
        初始化视频读取器。
        
        Args:
            video_path: 视频文件路径
            
        Raises:
            VideoReaderError: 文件不存在或格式不支持
        """
        self.video_path = video_path
        self._cap: Optional[cv2.VideoCapture] = None
        self._fps: float = 0.0
        self._total_frames: int = 0
        self._frame_width: int = 0
        self._frame_height: int = 0
        self._current_frame: int = 0
        
        self._validate_and_open()
    
    def _validate_and_open(self) -> None:
        """验证视频文件并打开"""
        # 检查文件是否存在
        if not os.path.exists(self.video_path):
            raise VideoReaderError(
                ErrorCodes.VIDEO_NOT_FOUND,
                f"视频文件不存在: {self.video_path}"
            )
        
        # 检查文件格式
        ext = os.path.splitext(self.video_path)[1].lower()
        if ext not in SUPPORTED_FORMATS:
            raise VideoReaderError(
                ErrorCodes.UNSUPPORTED_FORMAT,
                f"不支持的视频格式: {ext}，支持的格式: {SUPPORTED_FORMATS}"
            )
        
        # 打开视频文件
        self._cap = cv2.VideoCapture(self.video_path)
        if not self._cap.isOpened():
            raise VideoReaderError(
                ErrorCodes.CORRUPTED_FILE,
                f"无法打开视频文件: {self.video_path}"
            )
        
        # 获取视频属性
        self._fps = self._cap.get(cv2.CAP_PROP_FPS)
        self._total_frames = int(self._cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self._frame_width = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self._frame_height = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        
        # 验证视频有效性
        if self._total_frames <= 0 or self._fps <= 0:
            self._cap.release()
            raise VideoReaderError(
                ErrorCodes.CORRUPTED_FILE,
                f"视频文件损坏或无效: {self.video_path}"
            )
    
    def get_fps(self) -> float:
        """获取视频帧率"""
        return self._fps
    
    def get_total_frames(self) -> int:
        """获取视频总帧数"""
        return self._total_frames
    
    def get_frame_size(self) -> Tuple[int, int]:
        """获取帧尺寸 (width, height)"""
        return (self._frame_width, self._frame_height)
    
    def get_duration(self) -> float:
        """获取视频时长（秒）"""
        if self._fps > 0:
            return self._total_frames / self._fps
        return 0.0
    
    def read_frame(self) -> Optional[Frame]:
        """
        读取下一帧。
        
        Returns:
            Frame 对象，如果视频结束则返回 None
        """
        if self._cap is None or not self._cap.isOpened():
            return None
        
        ret, image = self._cap.read()
        if not ret:
            return None
        
        frame_idx = self._current_frame
        timestamp = frame_idx / self._fps if self._fps > 0 else 0.0
        self._current_frame += 1
        
        return Frame(image=image, frame_idx=frame_idx, timestamp=timestamp)
    
    def seek(self, frame_idx: int) -> bool:
        """
        跳转到指定帧。
        
        Args:
            frame_idx: 目标帧索引
            
        Returns:
            是否成功
        """
        if self._cap is None:
            return False
        
        if 0 <= frame_idx < self._total_frames:
            self._cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            self._current_frame = frame_idx
            return True
        return False
    
    def reset(self) -> None:
        """重置到视频开头"""
        self.seek(0)
    
    def release(self) -> None:
        """释放资源"""
        if self._cap is not None:
            self._cap.release()
            self._cap = None
    
    def __iter__(self) -> Iterator[Frame]:
        """帧迭代器"""
        self.reset()
        while True:
            frame = self.read_frame()
            if frame is None:
                break
            yield frame
    
    def __enter__(self) -> "VideoReader":
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.release()
    
    def __len__(self) -> int:
        return self._total_frames
    
    def __del__(self) -> None:
        self.release()
