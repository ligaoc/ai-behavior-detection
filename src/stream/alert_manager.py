"""
Alert Manager - 告警管理器
实现告警阈值检查、告警去重和告警状态重置。
"""
import logging
from dataclasses import dataclass, field
from typing import Dict, Optional, Callable, List

from src.models import AlertInfo


logger = logging.getLogger(__name__)


# 默认告警阈值
DEFAULT_THRESHOLDS = {
    "using_phone": 10.0,  # 玩手机超过 10 秒告警
    "sleeping": 10.0,     # 睡觉超过 10 秒告警
}

# 告警消息模板
ALERT_MESSAGES = {
    "using_phone": "ID-{person_id} 玩手机已持续 {duration:.1f} 秒，请注意！",
    "sleeping": "ID-{person_id} 睡觉已持续 {duration:.1f} 秒，请注意！",
}

# 可告警的行为类型
ALERTABLE_BEHAVIORS = {"using_phone", "sleeping"}


@dataclass
class BehaviorState:
    """人员行为状态"""
    person_id: int
    current_behavior: str = "unknown"
    behavior_start_time: float = 0.0
    duration: float = 0.0
    alerted: bool = False  # 是否已发送告警
    
    def update(self, behavior: str, timestamp: float) -> bool:
        """
        更新行为状态
        
        Args:
            behavior: 当前检测到的行为
            timestamp: 当前时间戳
            
        Returns:
            行为是否发生变化
        """
        if behavior != self.current_behavior:
            # 行为变化，重置状态
            self.current_behavior = behavior
            self.behavior_start_time = timestamp
            self.duration = 0.0
            self.alerted = False
            return True
        
        # 行为持续，更新持续时间
        self.duration = timestamp - self.behavior_start_time
        return False
    
    def reset_alert(self) -> None:
        """重置告警状态"""
        self.alerted = False
    
    def mark_alerted(self) -> None:
        """标记已告警"""
        self.alerted = True


class AlertManager:
    """
    告警管理器
    
    功能：
    - 跟踪每个人员的行为状态和持续时间
    - 当行为持续时间超过阈值时触发告警
    - 实现告警去重（同一人员同一行为只告警一次）
    - 当行为恢复正常时重置告警状态
    
    Usage:
        manager = AlertManager(thresholds={"using_phone": 5.0})
        
        # 检查告警
        alert = manager.check_alert(person_id=1, behavior="using_phone", timestamp=10.5)
        if alert:
            print(f"告警: {alert.message}")
        
        # 获取行为持续时间
        duration = manager.get_behavior_duration(person_id=1)
    """
    
    def __init__(
        self,
        thresholds: Optional[Dict[str, float]] = None,
        on_alert: Optional[Callable[[AlertInfo], None]] = None,
    ):
        """
        初始化告警管理器
        
        Args:
            thresholds: 告警阈值配置，如 {"using_phone": 5.0, "sleeping": 10.0}
            on_alert: 告警回调函数
        """
        self._thresholds = thresholds or DEFAULT_THRESHOLDS.copy()
        self._on_alert = on_alert
        
        # 人员行为状态：person_id -> BehaviorState
        self._states: Dict[int, BehaviorState] = {}
        
        # 告警历史（用于统计）
        self._alert_history: List[AlertInfo] = []
    
    def get_or_create_state(self, person_id: int) -> BehaviorState:
        """获取或创建人员行为状态"""
        if person_id not in self._states:
            self._states[person_id] = BehaviorState(person_id=person_id)
        return self._states[person_id]
    
    def check_alert(
        self,
        person_id: int,
        behavior: str,
        timestamp: float,
    ) -> Optional[AlertInfo]:
        """
        检查是否需要触发告警
        
        Args:
            person_id: 人员 ID
            behavior: 当前行为类型
            timestamp: 当前时间戳
            
        Returns:
            AlertInfo 如果触发告警，否则 None
        """
        state = self.get_or_create_state(person_id)
        behavior_changed = state.update(behavior, timestamp)
        
        # 如果行为变化且之前是可告警行为，现在是正常行为，重置告警状态
        if behavior_changed and behavior == "normal":
            # 行为恢复正常，告警状态已在 update 中重置
            logger.debug(f"人员 {person_id} 行为恢复正常，告警状态已重置")
        
        # 检查是否需要告警
        if behavior not in ALERTABLE_BEHAVIORS:
            return None
        
        threshold = self._thresholds.get(behavior)
        if threshold is None:
            return None
        
        # 检查是否超过阈值且未告警
        if state.duration >= threshold and not state.alerted:
            state.mark_alerted()
            
            # 生成告警消息
            message_template = ALERT_MESSAGES.get(
                behavior,
                "ID-{person_id} 异常行为持续 {duration:.1f} 秒"
            )
            message = message_template.format(
                person_id=person_id,
                duration=state.duration
            )
            
            alert = AlertInfo(
                person_id=person_id,
                alert_type=behavior,
                duration=state.duration,
                start_time=state.behavior_start_time,
                message=message,
            )
            
            # 记录告警历史
            self._alert_history.append(alert)
            
            # 调用回调
            if self._on_alert:
                self._on_alert(alert)
            
            logger.warning(f"触发告警: {message}")
            return alert
        
        return None
    
    def get_behavior_duration(self, person_id: int) -> float:
        """
        获取指定人员当前行为的持续时间
        
        Args:
            person_id: 人员 ID
            
        Returns:
            持续时间（秒），如果人员不存在返回 0.0
        """
        state = self._states.get(person_id)
        if state is None:
            return 0.0
        return state.duration
    
    def get_behavior_state(self, person_id: int) -> Optional[BehaviorState]:
        """获取人员行为状态"""
        return self._states.get(person_id)
    
    def get_all_states(self) -> Dict[int, BehaviorState]:
        """获取所有人员的行为状态"""
        return self._states.copy()
    
    def reset_person(self, person_id: int) -> None:
        """重置指定人员的状态"""
        if person_id in self._states:
            del self._states[person_id]
    
    def reset_all(self) -> None:
        """重置所有状态"""
        self._states.clear()
    
    def get_alert_count(self) -> int:
        """获取告警总数"""
        return len(self._alert_history)
    
    def get_alert_history(self) -> List[AlertInfo]:
        """获取告警历史"""
        return self._alert_history.copy()
    
    def update_thresholds(self, thresholds: Dict[str, float]) -> None:
        """
        更新告警阈值
        
        Args:
            thresholds: 新的阈值配置
        """
        self._thresholds.update(thresholds)
        logger.info(f"告警阈值已更新: {self._thresholds}")
    
    def get_thresholds(self) -> Dict[str, float]:
        """获取当前告警阈值"""
        return self._thresholds.copy()
