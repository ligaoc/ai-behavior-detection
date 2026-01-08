"""
Callback Manager - 告警回调管理器
实现 HMAC-SHA256 签名和异步 HTTP 回调发送功能。
"""
import asyncio
import hashlib
import hmac
import json
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import aiohttp


logger = logging.getLogger(__name__)


class CallbackEventType(str, Enum):
    """回调事件类型"""
    ALERT = "alert"
    SNAPSHOT = "snapshot"
    ENTRY = "entry"
    EXIT = "exit"


@dataclass
class CallbackPayload:
    """回调数据载荷"""
    event_type: CallbackEventType
    session_id: str
    timestamp: str
    data: Dict[str, Any]
    
    def to_dict(self) -> dict:
        return {
            "event_type": self.event_type.value,
            "session_id": self.session_id,
            "timestamp": self.timestamp,
            "data": self.data,
        }
    
    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, separators=(",", ":"))


@dataclass
class CallbackResult:
    """回调结果"""
    success: bool
    status_code: Optional[int] = None
    response_body: Optional[str] = None
    error_message: Optional[str] = None
    attempts: int = 1
    duration_ms: float = 0.0


class CallbackManager:
    """
    告警回调管理器
    
    功能：
    - 生成 HMAC-SHA256 签名
    - 异步发送 HTTP 回调
    - 支持失败重试机制（默认重试3次）
    - 回调队列管理
    
    Usage:
        manager = CallbackManager(
            callback_url="http://admin-backend:8080/api/ai/callback",
            callback_secret="your-secret-key"
        )
        
        # 发送告警回调
        result = await manager.send_alert_callback(
            session_id="sess_xxx",
            person_id=3,
            alert_type="using_phone",
            duration=15.5,
            snapshot_id="snap_xxx"
        )
    """
    
    def __init__(
        self,
        callback_url: Optional[str] = None,
        callback_secret: Optional[str] = None,
        max_retries: int = 3,
        retry_delay: float = 1.0,
        timeout: float = 10.0,
    ):
        """
        初始化回调管理器
        
        Args:
            callback_url: 回调地址
            callback_secret: 签名密钥
            max_retries: 最大重试次数
            retry_delay: 重试间隔（秒）
            timeout: 请求超时时间（秒）
        """
        self._callback_url = callback_url
        self._callback_secret = callback_secret
        self._max_retries = max_retries
        self._retry_delay = retry_delay
        self._timeout = timeout
        self._enabled = bool(callback_url and callback_secret)
        
        # 统计信息
        self._total_sent = 0
        self._total_success = 0
        self._total_failed = 0
        
        if self._enabled:
            logger.info(f"回调管理器已启用，目标地址: {callback_url}")
        else:
            logger.info("回调管理器未配置，回调功能已禁用")
    
    @property
    def enabled(self) -> bool:
        """是否启用回调"""
        return self._enabled
    
    def configure(self, callback_url: str, callback_secret: str):
        """配置回调参数"""
        self._callback_url = callback_url
        self._callback_secret = callback_secret
        self._enabled = bool(callback_url and callback_secret)
        logger.info(f"回调管理器已配置，目标地址: {callback_url}")
    
    def disable(self):
        """禁用回调"""
        self._enabled = False
        logger.info("回调管理器已禁用")
    
    def generate_signature(self, payload: str, timestamp: str) -> str:
        """
        生成 HMAC-SHA256 签名
        
        Args:
            payload: JSON 格式的请求体
            timestamp: ISO 格式时间戳
            
        Returns:
            十六进制签名字符串
        """
        if not self._callback_secret:
            return ""
        
        # 签名内容：timestamp + payload
        sign_content = f"{timestamp}{payload}"
        
        signature = hmac.new(
            self._callback_secret.encode("utf-8"),
            sign_content.encode("utf-8"),
            hashlib.sha256
        ).hexdigest()
        
        return signature
    
    def verify_signature(self, payload: str, timestamp: str, signature: str) -> bool:
        """
        验证签名
        
        Args:
            payload: JSON 格式的请求体
            timestamp: ISO 格式时间戳
            signature: 待验证的签名
            
        Returns:
            签名是否有效
        """
        expected = self.generate_signature(payload, timestamp)
        return hmac.compare_digest(expected, signature)
    
    def _get_iso_timestamp(self) -> str:
        """获取 ISO 格式时间戳"""
        return datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    
    async def _send_request(self, payload: CallbackPayload) -> CallbackResult:
        """发送单次 HTTP 请求"""
        if not self._enabled or not self._callback_url:
            return CallbackResult(
                success=False,
                error_message="回调未启用或未配置"
            )
        
        json_payload = payload.to_json()
        timestamp = payload.timestamp
        signature = self.generate_signature(json_payload, timestamp)
        
        headers = {
            "Content-Type": "application/json",
            "X-Callback-Signature": signature,
            "X-Callback-Timestamp": timestamp,
        }
        
        start_time = time.time()
        
        try:
            timeout = aiohttp.ClientTimeout(total=self._timeout)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.post(
                    self._callback_url,
                    data=json_payload,
                    headers=headers,
                ) as response:
                    duration_ms = (time.time() - start_time) * 1000
                    response_body = await response.text()
                    
                    success = 200 <= response.status < 300
                    
                    return CallbackResult(
                        success=success,
                        status_code=response.status,
                        response_body=response_body,
                        duration_ms=duration_ms,
                    )
        
        except asyncio.TimeoutError:
            duration_ms = (time.time() - start_time) * 1000
            return CallbackResult(
                success=False,
                error_message="请求超时",
                duration_ms=duration_ms,
            )
        
        except aiohttp.ClientError as e:
            duration_ms = (time.time() - start_time) * 1000
            return CallbackResult(
                success=False,
                error_message=f"网络错误: {str(e)}",
                duration_ms=duration_ms,
            )
        
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            return CallbackResult(
                success=False,
                error_message=f"未知错误: {str(e)}",
                duration_ms=duration_ms,
            )
    
    async def send_callback(self, payload: CallbackPayload) -> CallbackResult:
        """
        发送回调（带重试）
        
        Args:
            payload: 回调数据载荷
            
        Returns:
            CallbackResult 回调结果
        """
        if not self._enabled:
            logger.debug("回调未启用，跳过发送")
            return CallbackResult(success=True, error_message="回调未启用")
        
        self._total_sent += 1
        
        for attempt in range(1, self._max_retries + 1):
            result = await self._send_request(payload)
            result.attempts = attempt
            
            if result.success:
                self._total_success += 1
                logger.info(
                    f"回调发送成功: {payload.event_type.value}, "
                    f"尝试次数: {attempt}, 耗时: {result.duration_ms:.1f}ms"
                )
                return result
            
            logger.warning(
                f"回调发送失败 (尝试 {attempt}/{self._max_retries}): "
                f"{result.error_message or f'HTTP {result.status_code}'}"
            )
            
            if attempt < self._max_retries:
                await asyncio.sleep(self._retry_delay * attempt)
        
        self._total_failed += 1
        logger.error(f"回调发送最终失败: {payload.event_type.value}")
        return result

    
    async def send_alert_callback(
        self,
        session_id: str,
        person_id: int,
        alert_type: str,
        duration: float,
        snapshot_id: Optional[str] = None,
        message: Optional[str] = None,
    ) -> CallbackResult:
        """
        发送告警回调
        
        Args:
            session_id: 会话ID
            person_id: 人员ID
            alert_type: 告警类型
            duration: 持续时间
            snapshot_id: 抓拍ID
            message: 告警消息
            
        Returns:
            CallbackResult 回调结果
        """
        timestamp = self._get_iso_timestamp()
        
        data = {
            "person_id": person_id,
            "alert_type": alert_type,
            "duration": duration,
        }
        
        if snapshot_id:
            data["snapshot_id"] = snapshot_id
            data["snapshot_url"] = f"/api/v1/snapshots/{snapshot_id}"
        
        if message:
            data["message"] = message
        
        payload = CallbackPayload(
            event_type=CallbackEventType.ALERT,
            session_id=session_id,
            timestamp=timestamp,
            data=data,
        )
        
        return await self.send_callback(payload)
    
    async def send_entry_callback(
        self,
        session_id: str,
        person_id: int,
        current_count: int,
        entry_count: int,
        exit_count: int,
    ) -> CallbackResult:
        """
        发送入场回调
        
        Args:
            session_id: 会话ID
            person_id: 人员ID
            current_count: 当前人数
            entry_count: 入场总数
            exit_count: 离场总数
            
        Returns:
            CallbackResult 回调结果
        """
        timestamp = self._get_iso_timestamp()
        
        payload = CallbackPayload(
            event_type=CallbackEventType.ENTRY,
            session_id=session_id,
            timestamp=timestamp,
            data={
                "person_id": person_id,
                "current_count": current_count,
                "entry_count": entry_count,
                "exit_count": exit_count,
            },
        )
        
        return await self.send_callback(payload)
    
    async def send_exit_callback(
        self,
        session_id: str,
        person_id: int,
        current_count: int,
        entry_count: int,
        exit_count: int,
    ) -> CallbackResult:
        """
        发送离场回调
        
        Args:
            session_id: 会话ID
            person_id: 人员ID
            current_count: 当前人数
            entry_count: 入场总数
            exit_count: 离场总数
            
        Returns:
            CallbackResult 回调结果
        """
        timestamp = self._get_iso_timestamp()
        
        payload = CallbackPayload(
            event_type=CallbackEventType.EXIT,
            session_id=session_id,
            timestamp=timestamp,
            data={
                "person_id": person_id,
                "current_count": current_count,
                "entry_count": entry_count,
                "exit_count": exit_count,
            },
        )
        
        return await self.send_callback(payload)
    
    async def send_snapshot_callback(
        self,
        session_id: str,
        snapshot_id: str,
        person_id: int,
        alert_type: str,
    ) -> CallbackResult:
        """
        发送抓拍回调
        
        Args:
            session_id: 会话ID
            snapshot_id: 抓拍ID
            person_id: 人员ID
            alert_type: 告警类型
            
        Returns:
            CallbackResult 回调结果
        """
        timestamp = self._get_iso_timestamp()
        
        payload = CallbackPayload(
            event_type=CallbackEventType.SNAPSHOT,
            session_id=session_id,
            timestamp=timestamp,
            data={
                "snapshot_id": snapshot_id,
                "snapshot_url": f"/api/v1/snapshots/{snapshot_id}",
                "person_id": person_id,
                "alert_type": alert_type,
            },
        )
        
        return await self.send_callback(payload)
    
    def get_stats(self) -> Dict[str, int]:
        """获取统计信息"""
        return {
            "total_sent": self._total_sent,
            "total_success": self._total_success,
            "total_failed": self._total_failed,
        }
