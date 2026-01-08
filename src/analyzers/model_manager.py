"""
Model Manager - 全局模型管理器
管理 VLM 模型的单例实例，避免重复加载。
"""
import logging
import threading
from typing import Optional, Dict, Any

from src.analyzers.behavior_analyzer import BehaviorAnalyzer


logger = logging.getLogger(__name__)


class ModelManager:
    """
    全局模型管理器（单例模式）
    确保 VLM 模型只加载一次，多个会话共享使用。
    """
    
    _instance: Optional["ModelManager"] = None
    _lock = threading.Lock()
    
    def __new__(cls) -> "ModelManager":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._analyzer: Optional[BehaviorAnalyzer] = None
        self._analyzer_lock = threading.Lock()
        self._config: Dict[str, Any] = {}
        self._initialized = True
        logger.info("ModelManager 初始化完成")
    
    def get_analyzer(
        self,
        model_type: str = "qwen2-vl",
        model_name: str = None,
        device: str = "cuda",
        max_new_tokens: int = 256,
        temperature: float = 0.7,
    ) -> BehaviorAnalyzer:
        """
        获取或创建 BehaviorAnalyzer 实例
        
        如果配置相同，返回已有实例；否则创建新实例。
        """
        config = {
            "model_type": model_type,
            "model_name": model_name,
            "device": device,
            "max_new_tokens": max_new_tokens,
            "temperature": temperature,
        }
        
        with self._analyzer_lock:
            # 检查配置是否变化
            if self._analyzer is not None and self._config == config:
                logger.debug("复用已有的 BehaviorAnalyzer 实例")
                return self._analyzer
            
            # 配置变化或首次创建
            if self._analyzer is not None:
                logger.info("配置变化，重新创建 BehaviorAnalyzer")
            
            logger.info(f"创建 BehaviorAnalyzer: model_type={model_type}, model_name={model_name}")
            self._analyzer = BehaviorAnalyzer(
                model_type=model_type,
                model_name=model_name,
                device=device,
                max_new_tokens=max_new_tokens,
                temperature=temperature,
            )
            self._config = config
            
            return self._analyzer
    
    def preload_model(
        self,
        model_type: str = "qwen2-vl",
        model_name: str = None,
        device: str = "cuda",
        max_new_tokens: int = 256,
        temperature: float = 0.7,
    ) -> None:
        """
        预加载模型（在服务启动时调用）
        """
        analyzer = self.get_analyzer(
            model_type=model_type,
            model_name=model_name,
            device=device,
            max_new_tokens=max_new_tokens,
            temperature=temperature,
        )
        
        if not analyzer.is_loaded():
            logger.info("预加载 VLM 模型...")
            analyzer._backend.load_model()
            logger.info("VLM 模型预加载完成")
    
    def is_loaded(self) -> bool:
        """检查模型是否已加载"""
        return self._analyzer is not None and self._analyzer.is_loaded()
    
    def shutdown(self) -> None:
        """关闭并释放模型资源"""
        with self._analyzer_lock:
            if self._analyzer is not None:
                logger.info("释放 VLM 模型资源")
                self._analyzer = None
                self._config = {}


# 全局单例
_model_manager: Optional[ModelManager] = None


def get_model_manager() -> ModelManager:
    """获取全局 ModelManager 实例"""
    global _model_manager
    if _model_manager is None:
        _model_manager = ModelManager()
    return _model_manager
