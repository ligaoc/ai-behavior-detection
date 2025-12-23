"""
Configuration management for the AI Behavior Detection System.
"""
import os
import logging
from typing import Dict, Any, Optional
from dataclasses import dataclass, field

import yaml

from src.pipeline import PipelineConfig


logger = logging.getLogger(__name__)

# 默认配置文件路径
DEFAULT_CONFIG_PATH = "configs/config.yaml"


@dataclass
class VideoConfig:
    """视频配置"""
    supported_formats: list = field(default_factory=lambda: [".mp4", ".avi", ".mov"])


@dataclass
class DetectorConfig:
    """检测器配置"""
    model_path: str = "yolo11n.pt"
    confidence_threshold: float = 0.5
    iou_threshold: float = 0.45
    device: str = "cuda"
    classes: list = field(default_factory=lambda: [0])


@dataclass
class TrackerConfig:
    """跟踪器配置"""
    type: str = "bytetrack"
    track_thresh: float = 0.5
    track_buffer: int = 30
    match_thresh: float = 0.8


@dataclass
class AnalyzerConfig:
    """分析器配置"""
    current_model: str = "qwen2-vl"  # 当前使用的模型类型
    model_name: str = "Qwen/Qwen2-VL-2B-Instruct"  # 实际模型名称
    model_type: str = "qwen2-vl"  # 模型类型
    device: str = "cuda"
    max_new_tokens: int = 256
    temperature: float = 0.7
    sample_interval: float = 1.0


@dataclass
class APIConfig:
    """API 配置"""
    host: str = "0.0.0.0"
    port: int = 8000
    workers: int = 1


@dataclass
class LoggingConfig:
    """日志配置"""
    level: str = "INFO"
    format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"


@dataclass
class AppConfig:
    """应用配置"""
    video: VideoConfig = field(default_factory=VideoConfig)
    detector: DetectorConfig = field(default_factory=DetectorConfig)
    tracker: TrackerConfig = field(default_factory=TrackerConfig)
    analyzer: AnalyzerConfig = field(default_factory=AnalyzerConfig)
    api: APIConfig = field(default_factory=APIConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)
    
    def to_pipeline_config(self) -> PipelineConfig:
        """转换为 PipelineConfig"""
        return PipelineConfig(
            yolo_model_path=self.detector.model_path,
            yolo_confidence=self.detector.confidence_threshold,
            yolo_iou_threshold=self.detector.iou_threshold,
            track_thresh=self.tracker.track_thresh,
            track_buffer=self.tracker.track_buffer,
            match_thresh=self.tracker.match_thresh,
            vlm_model_name=self.analyzer.model_name,
            vlm_model_type=self.analyzer.model_type,
            vlm_max_tokens=self.analyzer.max_new_tokens,
            vlm_temperature=self.analyzer.temperature,
            sample_interval=self.analyzer.sample_interval,
            device=self.detector.device,
        )


def load_config(config_path: Optional[str] = None) -> AppConfig:
    """
    加载配置文件。
    
    Args:
        config_path: 配置文件路径，如果为 None 则使用默认路径
        
    Returns:
        AppConfig 对象
    """
    if config_path is None:
        config_path = DEFAULT_CONFIG_PATH
    
    config = AppConfig()
    
    if not os.path.exists(config_path):
        logger.warning(f"配置文件不存在: {config_path}，使用默认配置")
        return config
    
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f)
        
        if data is None:
            return config
        
        # 解析视频配置
        if 'video' in data:
            config.video = VideoConfig(
                supported_formats=data['video'].get('supported_formats', [".mp4", ".avi", ".mov"])
            )
        
        # 解析检测器配置
        if 'detector' in data:
            d = data['detector']
            config.detector = DetectorConfig(
                model_path=d.get('model_path', 'yolo11n.pt'),
                confidence_threshold=d.get('confidence_threshold', 0.5),
                iou_threshold=d.get('iou_threshold', 0.45),
                device=d.get('device', 'cuda'),
                classes=d.get('classes', [0])
            )
        
        # 解析跟踪器配置
        if 'tracker' in data:
            t = data['tracker']
            config.tracker = TrackerConfig(
                type=t.get('type', 'bytetrack'),
                track_thresh=t.get('track_thresh', 0.5),
                track_buffer=t.get('track_buffer', 30),
                match_thresh=t.get('match_thresh', 0.8)
            )
        
        # 解析分析器配置
        if 'analyzer' in data:
            a = data['analyzer']
            sample_interval = a.get('sample_interval', 1.0)
            # 验证抽帧间隔范围
            if not (0.5 <= sample_interval <= 5.0):
                logger.warning(
                    f"抽帧间隔 {sample_interval} 超出范围 [0.5, 5.0]，使用默认值 1.0"
                )
                sample_interval = 1.0
            
            # 获取当前模型类型
            current_model = a.get('current_model', 'qwen2-vl')
            
            # 从 models 配置中获取实际模型名称
            models_config = a.get('models', {})
            model_info = models_config.get(current_model, {})
            model_name = model_info.get('name', 'Qwen/Qwen2-VL-2B-Instruct')
            model_type = model_info.get('type', current_model)
            
            # 兼容旧配置格式
            if not models_config and 'model_name' in a:
                model_name = a.get('model_name')
                # 根据模型名称推断类型
                if 'qwen' in model_name.lower():
                    model_type = 'qwen2-vl'
                elif 'minicpm' in model_name.lower():
                    model_type = 'minicpm-v'
            
            config.analyzer = AnalyzerConfig(
                current_model=current_model,
                model_name=model_name,
                model_type=model_type,
                device=a.get('device', 'cuda'),
                max_new_tokens=a.get('max_new_tokens', 256),
                temperature=a.get('temperature', 0.7),
                sample_interval=sample_interval
            )
        
        # 解析 API 配置
        if 'api' in data:
            api = data['api']
            config.api = APIConfig(
                host=api.get('host', '0.0.0.0'),
                port=api.get('port', 8000),
                workers=api.get('workers', 1)
            )
        
        # 解析日志配置
        if 'logging' in data:
            log = data['logging']
            config.logging = LoggingConfig(
                level=log.get('level', 'INFO'),
                format=log.get('format', '%(asctime)s - %(name)s - %(levelname)s - %(message)s')
            )
        
        logger.info(f"配置加载成功: {config_path}")
        return config
        
    except Exception as e:
        logger.error(f"配置加载失败: {str(e)}，使用默认配置")
        return AppConfig()


def setup_logging(config: LoggingConfig) -> None:
    """设置日志"""
    logging.basicConfig(
        level=getattr(logging, config.level.upper(), logging.INFO),
        format=config.format
    )
