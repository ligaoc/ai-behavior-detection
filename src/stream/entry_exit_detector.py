"""
Entry Exit Detector - 入场离场检测器
基于人员跟踪ID实现入场和离场事件检测，维护人员计数统计。
"""
import logging
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Callable
from enum import Enum


logger = logging.getLogger(__name__)


class EventType(str, Enum):
    """事件类型"""
    ENTRY = "entry"
    EXIT = "exit"


@dataclass
class EntryExitEvent:
    """入场离场事件"""
    event_type: EventType
    person_id: int
    timestamp: float
    current_count: int
    entry_count: int
    exit_count: int
    
    def to_dict(self) -> dict:
        return {
            "event_type": self.event_type.value,
            "person_id": self.person_id,
            "timestamp": self.timestamp,
            "current_count": self.current_count,
            "entry_count": self.entry_count,
            "exit_count": self.exit_count,
        }


@dataclass
class PersonTrackingState:
    """人员跟踪状态"""
    person_id: int
    first_seen_time: float  # 首次出现时间
    last_seen_time: float   # 最后出现时间
    is_present: bool = True  # 是否在场
    has_exited: bool = False  # 是否已离场


@dataclass
class EntryExitStats:
    """入场离场统计"""
    current_count: int = 0   # 当前人数
    entry_count: int = 0     # 入场总人次
    exit_count: int = 0      # 离场总人次
    peak_count: int = 0      # 峰值人数
    
    def to_dict(self) -> dict:
        return {
            "current_count": self.current_count,
            "entry_count": self.entry_count,
            "exit_count": self.exit_count,
            "peak_count": self.peak_count,
        }


class EntryExitDetector:
    """
    入场离场检测器
    
    功能：
    - 检测新人员入场（新ID首次出现）
    - 检测人员离场（ID消失超过阈值时间）
    - 维护当前人数、入场总数、离场总数、峰值人数统计
    - 支持事件回调通知
    
    不变量（Invariants）：
    - current_count = entry_count - exit_count（任意时刻）
    - current_count >= 0
    - peak_count >= current_count
    - entry_count >= peak_count
    
    Usage:
        detector = EntryExitDetector(exit_timeout=5.0)
        
        # 每帧更新检测到的人员ID
        events = detector.update([1, 2, 3], timestamp=10.5)
        for event in events:
            print(f"{event.event_type}: person {event.person_id}")
        
        # 获取统计信息
        stats = detector.get_stats()
        print(f"当前人数: {stats.current_count}")
    """
    
    def __init__(
        self,
        exit_timeout: float = 5.0,
        on_entry: Optional[Callable[[EntryExitEvent], None]] = None,
        on_exit: Optional[Callable[[EntryExitEvent], None]] = None,
    ):
        """
        初始化入场离场检测器
        
        Args:
            exit_timeout: 离场判定超时时间（秒），人员消失超过此时间判定为离场
            on_entry: 入场事件回调
            on_exit: 离场事件回调
        """
        self._exit_timeout = exit_timeout
        self._on_entry = on_entry
        self._on_exit = on_exit
        
        # 人员跟踪状态：person_id -> PersonTrackingState
        self._tracking_states: Dict[int, PersonTrackingState] = {}
        
        # 统计信息
        self._stats = EntryExitStats()
        
        # 事件历史
        self._event_history: List[EntryExitEvent] = []
    
    def update(
        self,
        detected_person_ids: List[int],
        timestamp: Optional[float] = None,
    ) -> List[EntryExitEvent]:
        """
        更新检测到的人员ID列表，返回产生的事件
        
        Args:
            detected_person_ids: 当前帧检测到的人员ID列表
            timestamp: 当前时间戳，为None时使用系统时间
            
        Returns:
            产生的入场/离场事件列表
        """
        if timestamp is None:
            timestamp = time.time()
        
        events: List[EntryExitEvent] = []
        detected_set = set(detected_person_ids)
        
        # 1. 检测入场事件（新ID首次出现）
        for person_id in detected_person_ids:
            if person_id not in self._tracking_states:
                # 新人员入场
                self._tracking_states[person_id] = PersonTrackingState(
                    person_id=person_id,
                    first_seen_time=timestamp,
                    last_seen_time=timestamp,
                    is_present=True,
                    has_exited=False,
                )
                self._stats.entry_count += 1
                self._stats.current_count += 1
                
                # 更新峰值
                if self._stats.current_count > self._stats.peak_count:
                    self._stats.peak_count = self._stats.current_count
                
                event = EntryExitEvent(
                    event_type=EventType.ENTRY,
                    person_id=person_id,
                    timestamp=timestamp,
                    current_count=self._stats.current_count,
                    entry_count=self._stats.entry_count,
                    exit_count=self._stats.exit_count,
                )
                events.append(event)
                self._event_history.append(event)
                
                if self._on_entry:
                    self._on_entry(event)
                
                logger.info(f"入场: person_id={person_id}, 当前人数={self._stats.current_count}")
            
            elif self._tracking_states[person_id].has_exited:
                # 已离场的人员重新出现，视为新入场
                state = self._tracking_states[person_id]
                state.is_present = True
                state.has_exited = False
                state.last_seen_time = timestamp
                
                self._stats.entry_count += 1
                self._stats.current_count += 1
                
                # 更新峰值
                if self._stats.current_count > self._stats.peak_count:
                    self._stats.peak_count = self._stats.current_count
                
                event = EntryExitEvent(
                    event_type=EventType.ENTRY,
                    person_id=person_id,
                    timestamp=timestamp,
                    current_count=self._stats.current_count,
                    entry_count=self._stats.entry_count,
                    exit_count=self._stats.exit_count,
                )
                events.append(event)
                self._event_history.append(event)
                
                if self._on_entry:
                    self._on_entry(event)
                
                logger.info(f"重新入场: person_id={person_id}, 当前人数={self._stats.current_count}")
            
            else:
                # 更新最后出现时间
                self._tracking_states[person_id].last_seen_time = timestamp
        
        # 2. 检测离场事件（ID消失超过阈值）
        for person_id, state in list(self._tracking_states.items()):
            if state.is_present and person_id not in detected_set:
                # 人员不在当前帧中，检查是否超时
                time_since_last_seen = timestamp - state.last_seen_time
                
                if time_since_last_seen >= self._exit_timeout:
                    # 判定为离场
                    state.is_present = False
                    state.has_exited = True
                    
                    self._stats.exit_count += 1
                    self._stats.current_count -= 1
                    
                    event = EntryExitEvent(
                        event_type=EventType.EXIT,
                        person_id=person_id,
                        timestamp=timestamp,
                        current_count=self._stats.current_count,
                        entry_count=self._stats.entry_count,
                        exit_count=self._stats.exit_count,
                    )
                    events.append(event)
                    self._event_history.append(event)
                    
                    if self._on_exit:
                        self._on_exit(event)
                    
                    logger.info(f"离场: person_id={person_id}, 当前人数={self._stats.current_count}")
        
        return events
    
    def get_stats(self) -> EntryExitStats:
        """获取当前统计信息"""
        return EntryExitStats(
            current_count=self._stats.current_count,
            entry_count=self._stats.entry_count,
            exit_count=self._stats.exit_count,
            peak_count=self._stats.peak_count,
        )
    
    def get_current_count(self) -> int:
        """获取当前人数"""
        return self._stats.current_count
    
    def get_entry_count(self) -> int:
        """获取入场总人次"""
        return self._stats.entry_count
    
    def get_exit_count(self) -> int:
        """获取离场总人次"""
        return self._stats.exit_count
    
    def get_peak_count(self) -> int:
        """获取峰值人数"""
        return self._stats.peak_count
    
    def get_present_person_ids(self) -> Set[int]:
        """获取当前在场的人员ID集合"""
        return {
            pid for pid, state in self._tracking_states.items()
            if state.is_present
        }
    
    def get_event_history(self) -> List[EntryExitEvent]:
        """获取事件历史"""
        return self._event_history.copy()
    
    def get_tracking_state(self, person_id: int) -> Optional[PersonTrackingState]:
        """获取指定人员的跟踪状态"""
        return self._tracking_states.get(person_id)
    
    def reset(self) -> None:
        """重置所有状态"""
        self._tracking_states.clear()
        self._stats = EntryExitStats()
        self._event_history.clear()
        logger.info("入场离场检测器已重置")
    
    def set_exit_timeout(self, timeout: float) -> None:
        """设置离场判定超时时间"""
        self._exit_timeout = timeout
        logger.info(f"离场超时时间已设置为: {timeout}秒")
    
    def get_exit_timeout(self) -> float:
        """获取离场判定超时时间"""
        return self._exit_timeout
    
    def verify_invariants(self) -> bool:
        """
        验证不变量是否成立
        
        Returns:
            True 如果所有不变量成立，否则 False
        """
        # 不变量1: current_count = entry_count - exit_count
        if self._stats.current_count != self._stats.entry_count - self._stats.exit_count:
            logger.error(
                f"不变量违反: current_count({self._stats.current_count}) != "
                f"entry_count({self._stats.entry_count}) - exit_count({self._stats.exit_count})"
            )
            return False
        
        # 不变量2: current_count >= 0
        if self._stats.current_count < 0:
            logger.error(f"不变量违反: current_count({self._stats.current_count}) < 0")
            return False
        
        # 不变量3: peak_count >= current_count
        if self._stats.peak_count < self._stats.current_count:
            logger.error(
                f"不变量违反: peak_count({self._stats.peak_count}) < "
                f"current_count({self._stats.current_count})"
            )
            return False
        
        # 不变量4: entry_count >= peak_count
        if self._stats.entry_count < self._stats.peak_count:
            logger.error(
                f"不变量违反: entry_count({self._stats.entry_count}) < "
                f"peak_count({self._stats.peak_count})"
            )
            return False
        
        return True
