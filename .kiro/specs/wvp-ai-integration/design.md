# Design Document

## Overview

本设计文档描述智能工厂监控整合系统的技术架构和实现方案。系统将 WVP-GB28181-Pro 视频监控平台与 AI 行为检测系统整合，提供实时视频分析、异常行为告警、录像回放分析等功能。

整合项目位于 `D:\商业转化\整合AI的视频监控管理后台`，通过 API 调用和配置引用的方式复用原有项目的能力，而非复制代码。

## Architecture

### 系统架构图

```mermaid
graph TB
    subgraph "摄像头设备"
        CAM[GB28181 摄像头]
    end
    
    subgraph "WVP 视频平台 (Docker)"
        WVP[WVP-GB28181-Pro<br/>Java Spring Boot]
        ZLM[ZLMediaKit<br/>流媒体服务器]
        REDIS[(Redis)]
        MYSQL[(MySQL)]
    end
    
    subgraph "AI 检测服务 (Docker/GPU)"
        API[FastAPI Gateway<br/>:8000]
        RTSP_CLIENT[RTSP Client<br/>视频流拉取]
        DETECTOR[YOLO Detector<br/>人体检测]
        TRACKER[BoxMOT Tracker<br/>目标跟踪]
        VLM[VLM Analyzer<br/>行为分析]
        ALERT[Alert Manager<br/>告警管理]
    end
    
    subgraph "Web 前端 (Docker)"
        WEB[Vue.js 前端<br/>:3000]
    end
    
    subgraph "数据存储"
        SQLITE[(SQLite<br/>告警/任务)]
        FILES[文件存储<br/>截图/报告]
    end
    
    CAM -->|GB28181| ZLM
    ZLM <-->|SIP| WVP
    WVP --> REDIS
    WVP --> MYSQL
    
    ZLM -->|RTSP| RTSP_CLIENT
    RTSP_CLIENT --> DETECTOR
    DETECTOR --> TRACKER
    TRACKER --> VLM
    VLM --> ALERT
    
    API <--> WVP
    API --> ALERT
    ALERT --> SQLITE
    ALERT --> FILES
    
    WEB <-->|REST/WebSocket| API
    WEB -->|视频播放| ZLM
```

### 数据流图

```mermaid
sequenceDiagram
    participant User as 用户
    participant Web as Web 前端
    participant API as API Gateway
    participant WVP as WVP 平台
    participant ZLM as ZLMediaKit
    participant AI as AI 检测服务
    
    User->>Web: 选择摄像头开始分析
    Web->>API: POST /api/analysis/start
    API->>WVP: 获取摄像头 RTSP 地址
    WVP-->>API: 返回 RTSP URL
    API->>AI: 启动实时分析任务
    AI->>ZLM: 连接 RTSP 流
    
    loop 实时检测
        ZLM-->>AI: 视频帧
        AI->>AI: YOLO 检测 + 跟踪
        AI->>AI: VLM 行为分析
        alt 检测到异常
            AI->>API: 触发告警
            API->>Web: WebSocket 推送
            Web->>User: 显示告警通知
        end
    end
```

## Components and Interfaces

### 1. API Gateway (FastAPI)

主要职责：统一 API 入口，协调各组件通信。

```python
# 接口定义
class APIGateway:
    # 摄像头管理
    GET  /api/cameras                    # 获取摄像头列表
    GET  /api/cameras/{id}               # 获取摄像头详情
    GET  /api/cameras/{id}/stream        # 获取视频流地址
    
    # AI 分析控制
    POST /api/analysis/start             # 开始实时分析
    POST /api/analysis/stop              # 停止分析
    GET  /api/analysis/status/{camera_id} # 获取分析状态
    
    # 录像分析
    POST /api/recording/analyze          # 提交录像分析任务
    GET  /api/recording/task/{task_id}   # 查询任务进度
    GET  /api/recording/report/{task_id} # 获取分析报告
    
    # 告警管理
    GET  /api/alerts                      # 查询告警列表
    GET  /api/alerts/{id}                 # 获取告警详情
    PUT  /api/alerts/{id}/acknowledge     # 确认告警
    
    # 系统管理
    GET  /api/health                      # 健康检查
    GET  /api/config                      # 获取配置
    PUT  /api/config                      # 更新配置
    
    # WebSocket
    WS   /ws/alerts                       # 实时告警推送
    WS   /ws/detection/{camera_id}        # 实时检测结果推送
```

### 2. WVP Client

封装与 WVP 平台的交互。

```python
class WVPClient:
    """WVP API 客户端"""
    
    def __init__(self, base_url: str, username: str, password: str):
        """初始化客户端，自动登录获取 token"""
        
    async def get_devices(self) -> List[Device]:
        """获取所有设备列表"""
        
    async def get_channels(self, device_id: str) -> List[Channel]:
        """获取设备的通道列表"""
        
    async def get_stream_url(self, device_id: str, channel_id: str) -> str:
        """获取 RTSP 流地址"""
        
    async def get_recordings(self, device_id: str, start: datetime, end: datetime) -> List[Recording]:
        """获取录像列表"""
```

### 3. RTSP Stream Manager

管理 RTSP 视频流连接。

```python
class RTSPStreamManager:
    """RTSP 流管理器"""
    
    def __init__(self, reconnect_attempts: int = 3, reconnect_delay: float = 10.0):
        """初始化管理器"""
        
    async def connect(self, stream_url: str, camera_id: str) -> StreamHandle:
        """连接 RTSP 流，返回流句柄"""
        
    async def disconnect(self, camera_id: str) -> None:
        """断开指定摄像头的流"""
        
    def get_frame(self, camera_id: str) -> Optional[np.ndarray]:
        """获取最新帧（非阻塞）"""
        
    def iter_frames(self, camera_id: str) -> Iterator[Frame]:
        """迭代获取视频帧"""
```

### 4. Real-time Analysis Engine

实时分析引擎，复用原有 AI 项目的检测能力。

```python
class RealtimeAnalysisEngine:
    """实时分析引擎"""
    
    def __init__(self, ai_project_path: str, config: AnalysisConfig):
        """
        初始化引擎
        ai_project_path: 原 AI 项目路径，用于导入检测模块
        """
        
    async def start_analysis(self, camera_id: str, stream_url: str, 
                            alert_callback: Callable[[Alert], None]) -> str:
        """启动实时分析，返回任务 ID"""
        
    async def stop_analysis(self, camera_id: str) -> None:
        """停止分析"""
        
    def get_status(self, camera_id: str) -> AnalysisStatus:
        """获取分析状态"""
        
    def get_latest_result(self, camera_id: str) -> Optional[DetectionResult]:
        """获取最新检测结果"""
```

### 5. Alert Manager

告警管理，包括存储、推送、队列重试。

```python
class AlertManager:
    """告警管理器"""
    
    def __init__(self, db_path: str, screenshot_dir: str):
        """初始化告警管理器"""
        
    async def create_alert(self, alert: AlertCreate) -> Alert:
        """创建告警，保存截图，存入数据库"""
        
    async def push_to_websocket(self, alert: Alert) -> None:
        """通过 WebSocket 推送告警"""
        
    async def push_to_wvp(self, alert: Alert) -> bool:
        """推送告警到 WVP 平台"""
        
    async def retry_failed_alerts(self) -> None:
        """重试推送失败的告警"""
        
    async def query_alerts(self, filters: AlertFilter) -> List[Alert]:
        """查询告警列表"""
```

## Data Models

### 核心数据模型

```python
from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List
from enum import Enum

class BehaviorType(str, Enum):
    SLEEPING = "sleeping"
    USING_PHONE = "using_phone"
    NORMAL = "normal"
    UNKNOWN = "unknown"

class AlertStatus(str, Enum):
    PENDING = "pending"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"

class Camera(BaseModel):
    """摄像头信息"""
    id: str
    name: str
    device_id: str
    channel_id: str
    stream_url: Optional[str] = None
    is_online: bool = False
    is_analyzing: bool = False

class Alert(BaseModel):
    """告警信息"""
    id: str
    camera_id: str
    camera_name: str
    person_id: int
    behavior_type: BehaviorType
    confidence: float
    duration: float  # 持续时间（秒）
    screenshot_path: str
    created_at: datetime
    status: AlertStatus = AlertStatus.PENDING
    acknowledged_at: Optional[datetime] = None

class DetectionResult(BaseModel):
    """检测结果"""
    camera_id: str
    frame_idx: int
    timestamp: float
    persons: List[PersonResult]

class PersonResult(BaseModel):
    """人员检测结果"""
    person_id: int
    bbox: List[float]  # [x1, y1, x2, y2]
    behavior_type: BehaviorType
    confidence: float
    duration: float  # 当前行为持续时间

class AnalysisTask(BaseModel):
    """分析任务"""
    id: str
    camera_id: str
    task_type: str  # "realtime" | "recording"
    status: str  # "pending" | "running" | "completed" | "failed"
    progress: float  # 0.0 - 1.0
    created_at: datetime
    completed_at: Optional[datetime] = None
    result_path: Optional[str] = None

class AnalysisConfig(BaseModel):
    """分析配置"""
    yolo_confidence: float = 0.5
    sample_interval: float = 2.0  # VLM 抽帧间隔
    alert_thresholds: dict = {
        "sleeping": 10.0,
        "using_phone": 10.0
    }
```

### 数据库 Schema (SQLite)

```sql
-- 告警表
CREATE TABLE alerts (
    id TEXT PRIMARY KEY,
    camera_id TEXT NOT NULL,
    camera_name TEXT NOT NULL,
    person_id INTEGER NOT NULL,
    behavior_type TEXT NOT NULL,
    confidence REAL NOT NULL,
    duration REAL NOT NULL,
    screenshot_path TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    status TEXT DEFAULT 'pending',
    acknowledged_at TIMESTAMP,
    push_status TEXT DEFAULT 'pending',  -- pending/success/failed
    push_retry_count INTEGER DEFAULT 0
);

-- 分析任务表
CREATE TABLE analysis_tasks (
    id TEXT PRIMARY KEY,
    camera_id TEXT NOT NULL,
    task_type TEXT NOT NULL,
    status TEXT DEFAULT 'pending',
    progress REAL DEFAULT 0.0,
    total_frames INTEGER,
    processed_frames INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP,
    result_path TEXT,
    error_message TEXT
);

-- 配置表
CREATE TABLE configs (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```



## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

Based on the acceptance criteria analysis, the following correctness properties have been identified:

### Property 1: RTSP Reconnection Attempts
*For any* RTSP connection that disconnects, the system should attempt reconnection at most 3 times with appropriate delays, and the reconnection count should never exceed the configured maximum.
**Validates: Requirements 1.4**

### Property 2: Person ID Uniqueness and Stability
*For any* sequence of detection frames, each tracked person should maintain a unique and stable ID across frames, and no two different persons should share the same ID at any given time.
**Validates: Requirements 2.2**

### Property 3: Frame Sampling Interval Correctness
*For any* video stream with a given FPS and configured sample interval, the frames selected for VLM analysis should be spaced approximately by the configured interval (±1 frame tolerance).
**Validates: Requirements 2.3**

### Property 4: Behavior Type and Confidence Validity
*For any* VLM analysis result, the behavior type should be one of the defined enum values (sleeping/using_phone/normal/unknown), and the confidence should be a float in the range [0.0, 1.0].
**Validates: Requirements 2.4**

### Property 5: Alert Trigger Timing
*For any* person exhibiting abnormal behavior, an alert should be triggered if and only if the behavior duration exceeds the configured threshold. The alert should not trigger before the threshold is reached, and should trigger exactly once when the threshold is first exceeded.
**Validates: Requirements 2.5**

### Property 6: Alert Data Completeness
*For any* alert created by the system, it should contain all required fields: camera_id, person_id, behavior_type, duration, and screenshot_path. None of these fields should be null or empty.
**Validates: Requirements 3.2**

### Property 7: Failed Alert Queue and Retry
*For any* alert that fails to push, it should be added to the retry queue. When the connection is restored, all queued alerts should be retried in order, and successfully pushed alerts should be removed from the queue.
**Validates: Requirements 3.5**

### Property 8: Task ID Validity
*For any* recording analysis request, the system should return a valid task ID (non-empty string), and the task should be queryable using this ID.
**Validates: Requirements 4.2**

### Property 9: Progress Monotonicity
*For any* analysis task in progress, the reported progress (processed_frames) should be monotonically non-decreasing and should never exceed total_frames.
**Validates: Requirements 4.3**

### Property 10: Report Completeness
*For any* completed analysis task, the generated report should contain all alerts detected during the analysis, and the count of alerts in the report should match the count of alerts triggered during processing.
**Validates: Requirements 4.4**

### Property 11: Alert Filter Correctness
*For any* alert query with filters (time range, camera_id, behavior_type), all returned alerts should satisfy all specified filter conditions.
**Validates: Requirements 5.4**

### Property 12: Health Check Accuracy
*For any* component in the system, the health check API should correctly report its status (running/stopped/error), and the reported status should match the actual component state.
**Validates: Requirements 6.4**

### Property 13: Camera List with Analysis Status
*For any* call to the camera list API, each camera in the response should include an is_analyzing field that accurately reflects whether AI analysis is currently running for that camera.
**Validates: Requirements 7.1**

### Property 14: Analysis Start/Stop State Transition
*For any* camera, calling start_analysis should transition its state to analyzing, and calling stop_analysis should transition it back to not analyzing. These transitions should be idempotent (starting an already analyzing camera or stopping an already stopped camera should not cause errors).
**Validates: Requirements 7.2, 7.3**

### Property 15: Pagination Correctness
*For any* paginated API call with page_size and page_number parameters, the number of returned items should be at most page_size, and the items should be correctly offset based on page_number.
**Validates: Requirements 7.4**

### Property 16: Configuration Parsing and Application
*For any* valid configuration file, the system should correctly parse all settings and apply them to the respective components. Invalid configurations should be rejected with clear error messages.
**Validates: Requirements 8.5**

## Error Handling

### RTSP Connection Errors

| Error Type | Handling Strategy |
|------------|-------------------|
| Connection Timeout | 重试最多 3 次，每次间隔 10 秒 |
| Stream Interrupted | 自动重连，保持跟踪状态 |
| Invalid URL | 记录错误，通知用户，不重试 |
| Authentication Failed | 记录错误，通知用户，不重试 |

### AI Detection Errors

| Error Type | Handling Strategy |
|------------|-------------------|
| YOLO Model Load Failed | 启动时失败，记录错误并退出 |
| VLM Model Load Failed | 降级为仅 YOLO 检测，记录警告 |
| GPU Out of Memory | 减少并发分析数量，记录警告 |
| Frame Decode Error | 跳过该帧，继续处理 |

### API Errors

| Error Type | HTTP Status | Response |
|------------|-------------|----------|
| Camera Not Found | 404 | `{"error": "camera_not_found", "message": "..."}` |
| Analysis Already Running | 409 | `{"error": "analysis_already_running", "message": "..."}` |
| WVP Connection Failed | 503 | `{"error": "wvp_unavailable", "message": "..."}` |
| Invalid Parameters | 400 | `{"error": "invalid_params", "message": "..."}` |

## Testing Strategy

### Property-Based Testing

使用 **Hypothesis** 库进行属性测试，验证系统的正确性属性。

```python
# 示例：测试告警触发时机
from hypothesis import given, strategies as st

@given(
    behavior_sequence=st.lists(st.sampled_from(["sleeping", "normal"]), min_size=1),
    threshold=st.floats(min_value=1.0, max_value=30.0)
)
def test_alert_trigger_timing(behavior_sequence, threshold):
    """
    Property 5: Alert Trigger Timing
    验证告警在且仅在行为持续超过阈值时触发
    """
    tracker = BehaviorTracker(threshold=threshold)
    alerts = []
    
    for i, behavior in enumerate(behavior_sequence):
        alert = tracker.update(behavior, timestamp=i * 1.0)
        if alert:
            alerts.append((i, alert))
    
    # 验证：如果有告警，应该在正确的时间点触发
    for trigger_time, alert in alerts:
        assert trigger_time >= threshold
        # 验证是首次超过阈值
```

### Unit Testing

使用 **pytest** 进行单元测试：

- WVP Client API 调用测试（使用 mock）
- RTSP 连接管理测试
- 告警管理器测试
- 配置解析测试

### Integration Testing

- API 端到端测试
- WebSocket 推送测试
- Docker Compose 部署测试

## Project Structure

```
整合AI的视频监控管理后台/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py              # FastAPI 入口
│   │   ├── config.py            # 配置管理
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── cameras.py       # 摄像头 API
│   │   │   ├── analysis.py      # 分析控制 API
│   │   │   ├── alerts.py        # 告警 API
│   │   │   ├── health.py        # 健康检查 API
│   │   │   └── websocket.py     # WebSocket 处理
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── wvp_client.py    # WVP API 客户端
│   │   │   ├── rtsp_manager.py  # RTSP 流管理
│   │   │   ├── analysis_engine.py # 分析引擎
│   │   │   └── alert_manager.py # 告警管理
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── camera.py
│   │   │   ├── alert.py
│   │   │   └── task.py
│   │   └── db/
│   │       ├── __init__.py
│   │       └── database.py      # SQLite 数据库
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── test_wvp_client.py
│   │   ├── test_analysis_engine.py
│   │   ├── test_alert_manager.py
│   │   └── test_properties.py   # 属性测试
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── views/
│   │   ├── api/
│   │   └── App.vue
│   ├── package.json
│   └── Dockerfile
├── docker/
│   ├── docker-compose.yml       # 完整部署配置
│   ├── docker-compose.dev.yml   # 开发环境配置
│   └── .env.example
├── configs/
│   └── config.yaml              # 统一配置文件
├── scripts/
│   ├── start.bat                # Windows 启动脚本
│   ├── stop.bat                 # Windows 停止脚本
│   ├── start.sh                 # Linux 启动脚本
│   └── stop.sh                  # Linux 停止脚本
├── docs/
│   ├── API.md                   # API 文档
│   ├── DEPLOYMENT.md            # 部署文档
│   └── DEVELOPMENT.md           # 开发文档
└── README.md
```
