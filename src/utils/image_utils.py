"""
Image utility functions for the AI Behavior Detection System.
"""
from typing import Tuple, Optional
import numpy as np


def crop_person_image(
    frame: np.ndarray,
    bbox: Tuple[int, int, int, int],
    padding: float = 0.0
) -> Optional[np.ndarray]:
    """
    根据检测框裁剪人员区域图像。
    
    Args:
        frame: 原始图像 (BGR 格式)
        bbox: 边界框 (x1, y1, x2, y2)
        padding: 边界扩展比例 (0.0-1.0)，用于包含更多上下文
        
    Returns:
        裁剪后的图像，如果裁剪失败则返回 None
    """
    if frame is None or frame.size == 0:
        return None
    
    x1, y1, x2, y2 = bbox
    h, w = frame.shape[:2]
    
    # 验证边界框有效性
    if x1 >= x2 or y1 >= y2:
        return None
    
    # 应用 padding
    if padding > 0:
        box_w = x2 - x1
        box_h = y2 - y1
        pad_w = int(box_w * padding)
        pad_h = int(box_h * padding)
        x1 = max(0, x1 - pad_w)
        y1 = max(0, y1 - pad_h)
        x2 = min(w, x2 + pad_w)
        y2 = min(h, y2 + pad_h)
    
    # 裁剪到图像边界内
    x1 = max(0, min(x1, w - 1))
    y1 = max(0, min(y1, h - 1))
    x2 = max(x1 + 1, min(x2, w))
    y2 = max(y1 + 1, min(y2, h))
    
    # 裁剪图像
    cropped = frame[y1:y2, x1:x2].copy()
    
    if cropped.size == 0:
        return None
    
    return cropped


def resize_image(
    image: np.ndarray,
    target_size: Tuple[int, int],
    keep_aspect: bool = True
) -> np.ndarray:
    """
    调整图像大小。
    
    Args:
        image: 输入图像
        target_size: 目标尺寸 (width, height)
        keep_aspect: 是否保持宽高比
        
    Returns:
        调整后的图像
    """
    import cv2
    
    if image is None or image.size == 0:
        return image
    
    target_w, target_h = target_size
    h, w = image.shape[:2]
    
    if keep_aspect:
        # 计算缩放比例
        scale = min(target_w / w, target_h / h)
        new_w = int(w * scale)
        new_h = int(h * scale)
        
        # 缩放图像
        resized = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
        
        # 创建目标尺寸的画布并居中放置
        canvas = np.zeros((target_h, target_w, 3), dtype=np.uint8)
        x_offset = (target_w - new_w) // 2
        y_offset = (target_h - new_h) // 2
        canvas[y_offset:y_offset+new_h, x_offset:x_offset+new_w] = resized
        
        return canvas
    else:
        return cv2.resize(image, (target_w, target_h), interpolation=cv2.INTER_LINEAR)


def image_to_base64(image: np.ndarray) -> str:
    """
    将图像转换为 base64 字符串。
    
    Args:
        image: BGR 格式图像
        
    Returns:
        base64 编码的字符串
    """
    import cv2
    import base64
    
    if image is None or image.size == 0:
        return ""
    
    _, buffer = cv2.imencode('.jpg', image)
    return base64.b64encode(buffer).decode('utf-8')


def base64_to_image(base64_str: str) -> Optional[np.ndarray]:
    """
    将 base64 字符串转换为图像。
    
    Args:
        base64_str: base64 编码的字符串
        
    Returns:
        BGR 格式图像
    """
    import cv2
    import base64
    
    if not base64_str:
        return None
    
    try:
        img_data = base64.b64decode(base64_str)
        nparr = np.frombuffer(img_data, np.uint8)
        return cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    except Exception:
        return None
