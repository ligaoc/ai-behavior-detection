"""
Video Reader module for reading video from local files, RTSP streams, and HTTP streams.
"""
import os
import time
from typing import Iterator, Tuple, Optional
from dataclasses import dataclass
from enum import Enum
import cv2
import numpy as np

from src.models import ErrorResponse, ErrorCodes


# 支持的视频格式
SUPPORTED_FORMATS = {".mp4", ".avi", ".mov", ".mkv", ".wmv", ".flv"}


class VideoSourceType(str, Enum):
    """视频源类型"""
    FILE = "file"
    RTSP = "rtsp"
    HTTP = "http"


def detect_source_type(source: str) -> VideoSourceType:
    """
    自动检测视频源类型
    
    Args:
        source: 视频源地址
        
    Returns:
        VideoSourceType 枚举值
    """
    source_lower = source.lower()
    
    if source_lower.startswith("rtsp://"):
        return VideoSourceType.RTSP
    elif source_lower.startswith("http://") or source_lower.startswith("https://"):
        return VideoSourceType.HTTP
    else:
        return VideoSourceType.FILE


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
    视频读取器，支持读取本地视频文件、RTSP 流和 HTTP 流。
    
    Usage:
        # 本地文件
        reader = VideoReader("video.mp4")
        
        # RTSP 流
        reader = VideoReader("rtsp://192.168.1.100:554/stream1")
        
        # HTTP 流
        reader = VideoReader("http://example.com/video.mp4")
        
        for frame in reader:
            process(frame.image)
        reader.release()
    
    Or with context manager:
        with VideoReader("video.mp4") as reader:
            for frame in reader:
                process(frame.image)
    """
    
    def __init__(self, video_path: str, timeout: float = 10.0):
        """
        初始化视频读取器。
        
        Args:
            video_path: 视频文件路径或流地址
            timeout: 连接超时时间（秒），仅对流有效
            
        Raises:
            VideoReaderError: 文件不存在、格式不支持或无法连接
        """
        self.video_path = video_path
        self._timeout = timeout
        self._cap: Optional[cv2.VideoCapture] = None
        self._fps: float = 0.0
        self._total_frames: int = 0
        self._frame_width: int = 0
        self._frame_height: int = 0
        self._current_frame: int = 0
        self._start_time: float = 0.0
        
        # 检测视频源类型
        self._source_type = detect_source_type(video_path)
        
        self._validate_and_open()
    
    def _validate_and_open(self) -> None:
        """验证视频源并打开"""
        if self._source_type == VideoSourceType.FILE:
            self._open_file()
        else:
            self._open_stream()
    
    def _open_file(self) -> None:
        """打开本地视频文件"""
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
    
    def _open_stream(self) -> None:
        """打开视频流（RTSP/HTTP）"""
        # 设置 OpenCV 超时（毫秒）
        # 注意：这些选项可能不是所有平台都支持
        
        # 尝试打开流，使用FFMPEG后端以获得更好的兼容性
        self._cap = cv2.VideoCapture(self.video_path, cv2.CAP_FFMPEG)
        
        # 优化流读取参数以减少h264解码错误
        # 1. 减少缓冲区大小，降低延迟和内存占用
        self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        
        # 2. 设置超时（某些平台支持）
        # self._cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, int(self._timeout * 1000))
        # self._cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, 5000)
        
        # 等待连接
        start_time = time.time()
        while not self._cap.isOpened():
            if time.time() - start_time > self._timeout:
                raise VideoReaderError(
                    "SOURCE_UNREACHABLE",
                    f"无法连接到视频流: {self.video_path}（超时 {self._timeout} 秒）"
                )
            time.sleep(0.1)
        
        # 尝试读取第一帧以验证连接
        ret, frame = self._cap.read()
        if not ret or frame is None:
            self._cap.release()
            raise VideoReaderError(
                "SOURCE_UNREACHABLE",
                f"无法从视频流读取数据: {self.video_path}"
            )
        
        # 获取视频属性
        self._fps = self._cap.get(cv2.CAP_PROP_FPS)
        if self._fps <= 0:
            self._fps = 25.0  # 流的默认帧率
        
        self._frame_width = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self._frame_height = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        
        # 流没有总帧数，设为 -1 表示未知
        self._total_frames = -1
        
        # 重置到开始（对于流，这会重新连接）
        # 对于流，我们保留第一帧的读取位置
        self._current_frame = 1
        self._start_time = time.time()
    
    @property
    def source_type(self) -> VideoSourceType:
        """获取视频源类型"""
        return self._source_type
    
    def is_stream(self) -> bool:
        """是否是视频流"""
        return self._source_type in (VideoSourceType.RTSP, VideoSourceType.HTTP)
    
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
        
        # 对于流，增加错误容忍度
        max_retries = 3 if self.is_stream() else 1
        retry_count = 0
        
        while retry_count < max_retries:
            ret, image = self._cap.read()
            
            if ret and image is not None:
                # 成功读取帧
                frame_idx = self._current_frame
                
                # 对于流，使用实际经过的时间作为时间戳
                if self.is_stream():
                    timestamp = time.time() - self._start_time
                else:
                    timestamp = frame_idx / self._fps if self._fps > 0 else 0.0
                
                self._current_frame += 1
                
                return Frame(image=image, frame_idx=frame_idx, timestamp=timestamp)
            
            # 读取失败
            retry_count += 1
            
            if self.is_stream() and retry_count < max_retries:
                # 对于流，短暂等待后重试（可能是暂时性网络问题）
                time.sleep(0.05)
            else:
                # 文件读取失败或重试次数用尽
                return None
        
        return None
    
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
        """重置到视频开头（仅对文件有效）"""
        if not self.is_stream():
            self.seek(0)
        else:
            # 对于流，重置帧计数和开始时间
            self._current_frame = 0
            self._start_time = time.time()
    
    def release(self) -> None:
        """释放资源"""
        if self._cap is not None:
            self._cap.release()
            self._cap = None
    
    def __iter__(self) -> Iterator[Frame]:
        """帧迭代器"""
        if not self.is_stream():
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
