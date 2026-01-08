# Design Document: Factory Monitoring Integration

## Overview

本设计文档描述 AI 行为检测服务与工厂视频监控管理平台的对接方案。系统采用流式分析架构，通过 WebSocket 实时推送检测结果，并提供 Vue 前端用于演示对接效果。

### 系统架构

```
┌─────────────────────────────────────────────────────────────────┐
│                    Vue 监控前端 (monitoring/)                    │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐             │
│  │ 视频源输入  │  │ 实时数据展示 │  │ 告警面板    │             │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘             │
└─────────┼────────────────┼────────────────┼─────────────────────┘
          │ HTTP API       │ WebSocket      │
          ▼                ▼                ▼
┌─────────────────────────────────────────────────────────────────┐
│                   AI 行为检测服务 (FastAPI)                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │ REST API     │  │ WebSocket    │  │ Session      │          │
│  │ /api/v1/     │  │ /ws/         │  │ Manager      │          │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘          │
│         │                 │                 │                   │
│         └─────────────────┴─────────────────┘                   │
│                           │                                     │
│  ┌────────────────────────▼────────────────────────────────┐   │
│  │              Stream Analysis Engine                      │   │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐              │   │
│  │  │ Video    │  │ Detection│  │ Alert    │              │   │
│  │  │ Reader   │  │ Pipeline │  │ Manager  │              │   │
│  │  └──────────┘  └──────────┘  └──────────┘              │   │
│  └──────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

## Architecture

### 核心组件

1. **Session Manager** - 管理多个视频分析会话的生命周期
2. **Stream Analysis Engine** - 流式视频分析引擎，复用现有 DetectionPipeline
3. **WebSocket Manager** - 管理 WebSocket 连接和消息推送
4. **Alert Manager** - 告警生成和去重管理

### 数据流

```
视频源 → VideoReader → YOLO检测 → 人员跟踪 → VLM行为分析 → 结果聚合
                                                              ↓
                                              WebSocket推送 ← 告警检查
```

## Components and Interfaces

### 1. REST API 接口

#### 1.1 创建分析会话
```
POST /api/v1/stream/sessions
```

请求体：
```json
{
  "source": "rtsp://192.168.1.100:554/stream1",
  "source_type": "rtsp",
  "config": {
    "sample_interval": 1.0,
    "alert_thresholds": {
      "using_phone": 5.0,
      "sleeping": 10.0
    }
  }
}
```

响应：
```json
{
  "session_id": "sess_abc123",
  "status": "running",
  "source": "rtsp://192.168.1.100:554/stream1",
  "created_at": "2026-01-01T10:30:00.000Z",
  "websocket_url": "/ws/v1/sessions/sess_abc123"
}
```

#### 1.2 获取会话列表
```
GET /api/v1/stream/sessions
```

响应：
```json
{
  "sessions": [
    {
      "session_id": "sess_abc123",
      "status": "running",
      "source": "rtsp://...",
      "created_at": "2026-01-01T10:30:00.000Z",
      "frames_processed": 1500,
      "current_persons": 3,
      "duration_seconds": 60.5
    }
  ],
  "total": 1
}
```

#### 1.3 获取会话详情
```
GET /api/v1/stream/sessions/{session_id}
```

#### 1.4 停止会话
```
DELETE /api/v1/stream/sessions/{session_id}
```

响应：
```json
{
  "session_id": "sess_abc123",
  "status": "stopped",
  "final_stats": {
    "total_frames": 1800,
    "total_persons_detected": 5,
    "total_alerts": 2,
    "duration_seconds": 72.0
  }
}
```

#### 1.5 获取系统配置
```
GET /api/v1/stream/config
```

响应：
```json
{
  "supported_behaviors": ["sleeping", "using_phone", "normal"],
  "default_thresholds": {
    "using_phone": 10.0,
    "sleeping": 10.0
  },
  "sample_interval_range": [0.5, 5.0]
}
```

### 2. WebSocket 接口

#### 2.1 连接端点
```
WS /ws/v1/sessions/{session_id}
```

#### 2.2 消息类型

**检测结果消息：**
```json
{
  "type": "detection",
  "timestamp": "2026-01-01T10:30:45.123Z",
  "session_id": "sess_abc123",
  "frame_idx": 1500,
  "video_timestamp": 60.0,
  "persons": [
    {
      "person_id": 1,
      "bbox": [100, 50, 250, 400],
      "behavior": {
        "type": "using_phone",
        "confidence": 0.92,
        "description": "ID-1 的人员正在玩手机"
      },
      "duration": 8.5
    }
  ]
}
```

**告警消息：**
```json
{
  "type": "alert",
  "timestamp": "2026-01-01T10:30:50.000Z",
  "session_id": "sess_abc123",
  "alert": {
    "alert_id": "alert_20260101_103050_001",
    "alert_type": "using_phone",
    "severity": "warning",
    "person_id": 1,
    "duration": 10.2,
    "start_time": "2026-01-01T10:30:39.800Z",
    "message": "ID-1 玩手机已持续 10.2 秒，请注意！"
  }
}
```

**会话状态消息：**
```json
{
  "type": "status",
  "timestamp": "2026-01-01T10:31:00.000Z",
  "session_id": "sess_abc123",
  "status": "running",
  "frames_processed": 1800,
  "current_persons": 2
}
```

**错误消息：**
```json
{
  "type": "error",
  "timestamp": "2026-01-01T10:31:05.000Z",
  "session_id": "sess_abc123",
  "error_code": "STREAM_DISCONNECTED",
  "message": "视频流连接中断"
}
```

**会话结束消息：**
```json
{
  "type": "session_ended",
  "timestamp": "2026-01-01T10:32:00.000Z",
  "session_id": "sess_abc123",
  "reason": "video_ended",
  "final_stats": {
    "total_frames": 1920,
    "total_alerts": 3
  }
}
```

### 3. Session Manager

```python
class StreamSession:
    session_id: str
    source: str
    source_type: str  # "rtsp", "http", "file"
    status: str  # "pending", "running", "stopped", "error"
    config: SessionConfig
    created_at: datetime
    started_at: Optional[datetime]
    stopped_at: Optional[datetime]
    frames_processed: int
    current_persons: Dict[int, PersonState]
    alerts: List[AlertInfo]
    websocket_clients: Set[WebSocket]

class SessionManager:
    def create_session(source: str, config: SessionConfig) -> StreamSession
    def get_session(session_id: str) -> Optional[StreamSession]
    def list_sessions() -> List[StreamSession]
    def stop_session(session_id: str) -> SessionStats
    def add_websocket_client(session_id: str, ws: WebSocket) -> None
    def remove_websocket_client(session_id: str, ws: WebSocket) -> None
    def broadcast_message(session_id: str, message: dict) -> None
```

### 4. Stream Analysis Engine

```python
class StreamAnalyzer:
    def __init__(self, session: StreamSession, pipeline: DetectionPipeline):
        pass
    
    async def start(self) -> None:
        """启动流式分析，在后台线程中运行"""
        pass
    
    async def stop(self) -> SessionStats:
        """停止分析并返回统计信息"""
        pass
    
    def on_frame_result(self, result: FrameResult) -> None:
        """帧分析完成回调，推送 WebSocket 消息"""
        pass
    
    def on_alert(self, alert: AlertInfo) -> None:
        """告警触发回调，推送告警消息"""
        pass
```

## Data Models

### 请求/响应模型

```python
class CreateSessionRequest(BaseModel):
    source: str  # 视频源地址或文件路径
    source_type: Optional[str] = "auto"  # auto, rtsp, http, file
    config: Optional[SessionConfigRequest] = None

class SessionConfigRequest(BaseModel):
    sample_interval: Optional[float] = Field(default=1.0, ge=0.5, le=5.0)
    alert_thresholds: Optional[Dict[str, float]] = None

class SessionResponse(BaseModel):
    session_id: str
    status: str
    source: str
    source_type: str
    created_at: str  # ISO 8601
    websocket_url: str

class SessionStatusResponse(BaseModel):
    session_id: str
    status: str
    source: str
    created_at: str
    frames_processed: int
    current_persons: int
    duration_seconds: float
    alerts_count: int

class SessionStatsResponse(BaseModel):
    session_id: str
    status: str
    final_stats: Dict[str, Any]
```

### WebSocket 消息模型

```python
class WSDetectionMessage(BaseModel):
    type: Literal["detection"] = "detection"
    timestamp: str  # ISO 8601
    session_id: str
    frame_idx: int
    video_timestamp: float
    persons: List[WSPersonResult]

class WSPersonResult(BaseModel):
    person_id: int
    bbox: List[int]
    behavior: WSBehaviorResult
    duration: float

class WSBehaviorResult(BaseModel):
    type: str
    confidence: float
    description: str

class WSAlertMessage(BaseModel):
    type: Literal["alert"] = "alert"
    timestamp: str
    session_id: str
    alert: WSAlertInfo

class WSAlertInfo(BaseModel):
    alert_id: str
    alert_type: str
    severity: str
    person_id: int
    duration: float
    start_time: str
    message: str
```

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Session Creation Returns Valid Response
*For any* valid video source (RTSP URL, HTTP URL, or file path), creating a session SHALL return a response containing a non-empty session_id and status "running".
**Validates: Requirements 1.1, 1.2**

### Property 2: Invalid Source Returns Error
*For any* invalid video source (non-existent file, malformed URL, unreachable stream), creating a session SHALL return an error response with a non-empty error_code and error_message.
**Validates: Requirements 1.3**

### Property 3: Session Stop Terminates Processing
*For any* running session, calling stop SHALL change the session status to "stopped" and return final statistics.
**Validates: Requirements 1.4, 4.4**

### Property 4: Detection Results Contain Required Fields
*For any* detection result message pushed via WebSocket, it SHALL contain: ISO 8601 timestamp, session_id, frame_idx, video_timestamp, and persons array.
**Validates: Requirements 2.2, 2.3, 5.1, 5.2**

### Property 5: Person Results Contain Required Fields
*For any* person in a detection result, it SHALL contain: person_id, bbox (4 integers), behavior object with type/confidence/description, and duration.
**Validates: Requirements 5.3**

### Property 6: Alert Triggered When Threshold Exceeded
*For any* person whose behavior (using_phone or sleeping) duration exceeds the configured threshold, an alert message SHALL be generated.
**Validates: Requirements 3.1, 3.2**

### Property 7: Alert Contains Required Fields
*For any* alert message, it SHALL contain: alert_id, alert_type, severity, person_id, duration, start_time (ISO 8601), and message.
**Validates: Requirements 3.3, 5.4**

### Property 8: No Duplicate Alerts
*For any* person and behavior type combination that has already triggered an alert, no additional alert SHALL be sent until the behavior changes.
**Validates: Requirements 3.4**

### Property 9: Alert State Resets on Behavior Change
*For any* person whose behavior changes from an alertable type to "normal", the alert state SHALL reset, allowing future alerts for the same behavior.
**Validates: Requirements 3.5**

### Property 10: Session List Contains All Active Sessions
*For any* set of created sessions that have not been stopped, querying the session list SHALL return all of them.
**Validates: Requirements 4.1**

### Property 11: Session Status Contains Required Fields
*For any* session status query, the response SHALL contain: session_id, status, source, created_at, frames_processed, current_persons, and duration_seconds.
**Validates: Requirements 4.2, 4.3**

### Property 12: Custom Thresholds Applied
*For any* session created with custom alert thresholds, those thresholds SHALL be used instead of defaults when checking alert conditions.
**Validates: Requirements 7.1**

### Property 13: Default Thresholds Used When Not Specified
*For any* session created without specifying alert thresholds, the system default thresholds SHALL be applied.
**Validates: Requirements 7.2**

### Property 14: Timestamp Format Validation
*For any* timestamp field in API responses or WebSocket messages, it SHALL conform to ISO 8601 format (YYYY-MM-DDTHH:mm:ss.sssZ).
**Validates: Requirements 2.3, 5.1**

## Error Handling

### 错误码定义

| 错误码 | HTTP 状态码 | 描述 |
|--------|------------|------|
| SESSION_NOT_FOUND | 404 | 会话不存在 |
| SESSION_ALREADY_STOPPED | 400 | 会话已停止 |
| INVALID_SOURCE | 400 | 无效的视频源 |
| SOURCE_UNREACHABLE | 400 | 视频源无法连接 |
| STREAM_DISCONNECTED | - | 视频流连接中断（WebSocket） |
| VIDEO_ENDED | - | 视频播放结束（WebSocket） |
| INVALID_CONFIG | 400 | 配置参数无效 |
| MAX_SESSIONS_REACHED | 429 | 达到最大会话数限制 |

### 错误响应格式

```json
{
  "error_code": "INVALID_SOURCE",
  "error_message": "视频源格式无效或无法访问",
  "details": {
    "source": "rtsp://invalid",
    "reason": "Connection refused"
  }
}
```

## Testing Strategy

### 单元测试
- Session Manager 的会话生命周期管理
- WebSocket 消息序列化/反序列化
- 时间戳格式化函数
- 告警去重逻辑

### 属性测试
- 使用 Hypothesis 库进行属性测试
- 每个属性测试运行至少 100 次迭代
- 测试标签格式: **Feature: factory-monitoring-integration, Property N: {property_text}**

### 集成测试
- REST API 端点测试
- WebSocket 连接和消息推送测试
- 完整流程测试（创建会话 → 接收数据 → 停止会话）

### 前端测试
- Vue 组件渲染测试
- API 调用集成测试
- WebSocket 连接测试

## Vue Frontend Design (monitoring/)

### 项目结构

```
monitoring/
├── index.html
├── package.json
├── vite.config.js
├── src/
│   ├── main.js
│   ├── App.vue
│   ├── components/
│   │   ├── VideoSourceInput.vue    # 视频源输入组件
│   │   ├── SessionStatus.vue       # 会话状态显示
│   │   ├── PersonList.vue          # 人员列表组件
│   │   ├── AlertPanel.vue          # 告警面板组件
│   │   └── DetectionLog.vue        # 检测日志组件
│   ├── composables/
│   │   ├── useSession.js           # 会话管理逻辑
│   │   └── useWebSocket.js         # WebSocket 连接逻辑
│   └── api/
│       └── index.js                # API 调用封装
└── public/
```

### 核心功能

1. **视频源输入** - 支持输入 RTSP/HTTP URL 或选择本地文件
2. **会话控制** - 启动/停止分析会话
3. **实时数据展示** - 显示检测到的人员和行为状态
4. **告警面板** - 醒目展示告警信息
5. **检测日志** - 滚动显示检测历史
