# Design Document: AI实时监测管理

## Overview

本设计文档描述了 AI 实时监测管理模块的技术架构和实现方案。该模块通过集成独立的 AI 视频分析服务与 Spring Boot 管理后台，实现会议现场的实时监控、人体检测、行为识别、违规抓拍和事件报告等功能。

### 系统架构

```
┌─────────────────────────────────────────────────────────────────────┐
│                    前端 (Vue3 + Element Plus)                        │
│  ┌──────────────┐  ┌──────────────┐  ┌────────────────────────────┐ │
│  │ 摄像头配置    │  │ 实时监控     │  │ 违规记录/事件报告           │ │
│  └──────────────┘  └──────────────┘  └────────────────────────────┘ │
│         │                 │ WebSocket                  │             │
└─────────┼─────────────────┼────────────────────────────┼─────────────┘
          │                 │                            │
          ▼                 ▼                            ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    管理后台 (Spring Boot)                            │
│  ┌──────────────┐  ┌──────────────┐  ┌────────────────────────────┐ │
│  │ 摄像头管理    │  │ AI服务代理   │  │ 监控记录/告警/报告管理      │ │
│  │ Controller   │  │ Service      │  │ Service                    │ │
│  └──────────────┘  └──────────────┘  └────────────────────────────┘ │
│         │                 │                            │             │
│         ▼                 ▼                            ▼             │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │                    数据库 (MySQL/Oracle)                      │   │
│  │  ai_camera | ai_monitor_session | ai_alert | ai_violation    │   │
│  └──────────────────────────────────────────────────────────────┘   │
└─────────────────────────────┬───────────────────────────────────────┘
                              │ HTTP API / Callback
                              ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    AI 服务 (FastAPI + YOLO + VLM)                    │
│  ┌──────────────┐  ┌──────────────┐  ┌────────────────────────────┐ │
│  │ 流式分析     │  │ 行为识别     │  │ 抓拍存储                    │ │
│  │ StreamRouter │  │ VLM Analyzer │  │ SnapshotManager            │ │
│  └──────────────┘  └──────────────┘  └────────────────────────────┘ │
│         │                                                            │
│         ▼ RTSP/RTMP/HTTP                                            │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │                    会议室摄像头                                │   │
│  └──────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
```

## Architecture

### 技术栈

| 层级 | 技术选型 | 说明 |
|------|----------|------|
| 前端 | Vue3 + TypeScript + Element Plus | 现有项目技术栈 |
| 后端 | Spring Boot + MyBatis Plus | 现有项目技术栈 |
| AI服务 | FastAPI + YOLO11 + Qwen-VL | 现有AI项目 |
| 数据库 | MySQL/Oracle | 现有项目支持 |
| 通信 | HTTP REST + WebSocket | 实时数据推送 |

### 模块划分

1. **AI服务增强模块** (yolo+本地模型)
   - 告警回调机制
   - 抓拍图片管理
   - 入场离场统计
   - 多格式视频流支持

2. **后端集成模块** (basic-platform)
   - 摄像头配置管理
   - AI服务代理层
   - 监控会话管理
   - 告警和报告管理

3. **前端展示模块** (basic-ui)
   - 摄像头配置页面
   - 实时监控页面
   - 违规记录页面
   - 事件报告页面

## Components and Interfaces

### AI服务接口设计

#### 1. 创建分析会话
```
POST /api/v1/stream/sessions
Request:
{
  "source": "rtsp://192.168.1.100:554/stream",
  "source_type": "rtsp",  // rtsp, rtmp, http, file
  "config": {
    "sample_interval": 2.0,
    "alert_thresholds": {
      "using_phone": 10.0,
      "sleeping": 10.0
    },
    "callback_url": "http://admin-backend:8080/api/ai/callback",
    "callback_secret": "xxx"
  }
}
Response:
{
  "session_id": "uuid",
  "status": "running",
  "websocket_url": "ws://ai-service:8000/ws/stream/{session_id}"
}
```

#### 2. 停止分析会话
```
DELETE /api/v1/stream/sessions/{session_id}
Response:
{
  "session_id": "uuid",
  "status": "stopped",
  "final_stats": {
    "total_frames": 1000,
    "total_persons_detected": 50,
    "total_alerts": 3,
    "duration_seconds": 3600,
    "entry_count": 10,
    "exit_count": 8,
    "peak_count": 6
  }
}
```

#### 3. 测试视频流连接
```
POST /api/v1/stream/test-connection
Request:
{
  "source": "rtsp://192.168.1.100:554/stream",
  "source_type": "rtsp"
}
Response:
{
  "success": true,
  "message": "连接成功",
  "stream_info": {
    "width": 1920,
    "height": 1080,
    "fps": 25
  }
}
```

#### 4. 获取抓拍图片
```
GET /api/v1/snapshots/{snapshot_id}
Response: image/jpeg binary
```

#### 5. 告警回调接口 (AI服务 -> 管理后台)
```
POST {callback_url}
Headers:
  X-Callback-Signature: hmac-sha256签名
Request:
{
  "event_type": "alert",  // alert, snapshot, entry, exit
  "session_id": "uuid",
  "timestamp": "2026-01-07T10:30:00Z",
  "data": {
    "person_id": 3,
    "alert_type": "using_phone",
    "duration": 15.5,
    "snapshot_id": "snapshot-uuid",
    "snapshot_url": "/api/v1/snapshots/snapshot-uuid"
  }
}
```

### WebSocket 消息格式

#### 检测结果推送
```json
{
  "type": "detection",
  "timestamp": "2026-01-07T10:30:00Z",
  "frame_idx": 100,
  "persons": [
    {
      "person_id": 1,
      "bbox": [100, 200, 300, 500],
      "behavior": {
        "type": "normal",
        "confidence": 0.95,
        "description": "状态正常"
      }
    }
  ],
  "stats": {
    "current_count": 5,
    "entry_count": 10,
    "exit_count": 5
  }
}
```

#### 告警推送
```json
{
  "type": "alert",
  "timestamp": "2026-01-07T10:30:00Z",
  "alert": {
    "person_id": 3,
    "alert_type": "using_phone",
    "duration": 15.5,
    "message": "ID-3 的人员玩手机已持续 15.5 秒",
    "snapshot_url": "/api/v1/snapshots/xxx"
  }
}
```

#### 入场离场事件
```json
{
  "type": "entry",  // or "exit"
  "timestamp": "2026-01-07T10:30:00Z",
  "person_id": 5,
  "current_count": 6,
  "entry_count": 11,
  "exit_count": 5
}
```

### 管理后台接口设计

#### 摄像头管理
```
GET    /api/oa/ai/camera/list          # 摄像头列表
POST   /api/oa/ai/camera               # 新增摄像头
PUT    /api/oa/ai/camera               # 编辑摄像头
DELETE /api/oa/ai/camera/{id}          # 删除摄像头
POST   /api/oa/ai/camera/test/{id}     # 测试连接
POST   /api/oa/ai/camera/import        # 导入配置
GET    /api/oa/ai/camera/export        # 导出配置
```

#### 监控会话管理
```
POST   /api/oa/ai/monitor/start        # 开始监控
POST   /api/oa/ai/monitor/stop/{id}    # 停止监控
GET    /api/oa/ai/monitor/sessions     # 会话列表
GET    /api/oa/ai/monitor/stats        # 监控统计
```

#### 告警管理
```
GET    /api/oa/ai/alert/list           # 告警列表
PUT    /api/oa/ai/alert/handle/{id}    # 处理告警
GET    /api/oa/ai/alert/config         # 获取告警配置
PUT    /api/oa/ai/alert/config         # 更新告警配置
```

#### 违规报告
```
GET    /api/oa/ai/report/list          # 报告列表
GET    /api/oa/ai/report/{id}          # 报告详情
GET    /api/oa/ai/report/export/{id}   # 导出报告PDF
GET    /api/oa/ai/report/stats         # 统计分析
```

#### AI服务回调
```
POST   /api/oa/ai/callback             # 接收AI服务回调
```

## Data Models

### 数据库表设计

#### ai_camera (摄像头配置表)
```sql
CREATE TABLE ai_camera (
    id              BIGINT PRIMARY KEY AUTO_INCREMENT,
    camera_name     VARCHAR(100) NOT NULL COMMENT '摄像头名称',
    camera_code     VARCHAR(50) NOT NULL COMMENT '摄像头编号',
    meeting_room_id BIGINT COMMENT '关联会议室ID',
    location_desc   VARCHAR(200) COMMENT '位置描述',
    camera_model    VARCHAR(100) COMMENT '摄像头型号',
    ip_address      VARCHAR(50) COMMENT 'IP地址',
    stream_url      VARCHAR(500) NOT NULL COMMENT '视频流地址',
    stream_type     VARCHAR(20) DEFAULT 'rtsp' COMMENT '流类型: rtsp/rtmp/http',
    resolution      VARCHAR(20) COMMENT '分辨率',
    frame_rate      INT COMMENT '帧率',
    status          TINYINT DEFAULT 0 COMMENT '状态: 0离线 1在线',
    status_time     DATETIME COMMENT '状态更新时间',
    create_by       VARCHAR(64) COMMENT '创建者',
    create_time     DATETIME COMMENT '创建时间',
    update_by       VARCHAR(64) COMMENT '更新者',
    update_time     DATETIME COMMENT '更新时间',
    del_flag        TINYINT DEFAULT 0 COMMENT '删除标志',
    UNIQUE KEY uk_camera_code (camera_code)
) COMMENT 'AI监控摄像头配置表';
```

#### ai_monitor_session (监控会话表)
```sql
CREATE TABLE ai_monitor_session (
    id              BIGINT PRIMARY KEY AUTO_INCREMENT,
    session_id      VARCHAR(64) NOT NULL COMMENT 'AI服务会话ID',
    camera_id       BIGINT NOT NULL COMMENT '摄像头ID',
    meeting_id      BIGINT COMMENT '关联会议ID',
    start_time      DATETIME NOT NULL COMMENT '开始时间',
    end_time        DATETIME COMMENT '结束时间',
    status          TINYINT DEFAULT 1 COMMENT '状态: 1进行中 2已结束 3异常终止',
    total_frames    INT DEFAULT 0 COMMENT '总帧数',
    total_persons   INT DEFAULT 0 COMMENT '检测人数',
    total_alerts    INT DEFAULT 0 COMMENT '告警数量',
    entry_count     INT DEFAULT 0 COMMENT '入场人次',
    exit_count      INT DEFAULT 0 COMMENT '离场人次',
    peak_count      INT DEFAULT 0 COMMENT '峰值人数',
    create_by       VARCHAR(64) COMMENT '创建者',
    create_time     DATETIME COMMENT '创建时间',
    UNIQUE KEY uk_session_id (session_id)
) COMMENT 'AI监控会话记录表';
```

#### ai_alert (告警记录表)
```sql
CREATE TABLE ai_alert (
    id              BIGINT PRIMARY KEY AUTO_INCREMENT,
    session_id      BIGINT NOT NULL COMMENT '监控会话ID',
    camera_id       BIGINT NOT NULL COMMENT '摄像头ID',
    meeting_id      BIGINT COMMENT '关联会议ID',
    person_id       INT NOT NULL COMMENT '人员跟踪ID',
    alert_type      VARCHAR(50) NOT NULL COMMENT '告警类型: using_phone/sleeping',
    alert_time      DATETIME NOT NULL COMMENT '告警时间',
    duration        DECIMAL(10,2) COMMENT '持续时间(秒)',
    snapshot_id     VARCHAR(64) COMMENT '抓拍图片ID',
    snapshot_url    VARCHAR(500) COMMENT '抓拍图片URL',
    message         VARCHAR(500) COMMENT '告警消息',
    status          TINYINT DEFAULT 0 COMMENT '状态: 0待处理 1已处理 2已忽略',
    handle_by       VARCHAR(64) COMMENT '处理人',
    handle_time     DATETIME COMMENT '处理时间',
    handle_remark   VARCHAR(500) COMMENT '处理备注',
    create_time     DATETIME COMMENT '创建时间'
) COMMENT 'AI监控告警记录表';
```

#### ai_violation_report (违规事件报告表)
```sql
CREATE TABLE ai_violation_report (
    id              BIGINT PRIMARY KEY AUTO_INCREMENT,
    session_id      BIGINT NOT NULL COMMENT '监控会话ID',
    camera_id       BIGINT NOT NULL COMMENT '摄像头ID',
    meeting_id      BIGINT COMMENT '关联会议ID',
    report_time     DATETIME NOT NULL COMMENT '报告生成时间',
    monitor_duration INT COMMENT '监控时长(秒)',
    total_alerts    INT DEFAULT 0 COMMENT '违规总数',
    phone_alerts    INT DEFAULT 0 COMMENT '玩手机次数',
    sleep_alerts    INT DEFAULT 0 COMMENT '睡觉次数',
    entry_count     INT DEFAULT 0 COMMENT '入场人次',
    exit_count      INT DEFAULT 0 COMMENT '离场人次',
    peak_count      INT DEFAULT 0 COMMENT '峰值人数',
    report_content  TEXT COMMENT '报告内容JSON',
    create_time     DATETIME COMMENT '创建时间'
) COMMENT 'AI监控违规事件报告表';
```

#### ai_config (AI服务配置表)
```sql
CREATE TABLE ai_config (
    id              BIGINT PRIMARY KEY AUTO_INCREMENT,
    config_key      VARCHAR(100) NOT NULL COMMENT '配置键',
    config_value    VARCHAR(500) NOT NULL COMMENT '配置值',
    config_desc     VARCHAR(200) COMMENT '配置描述',
    create_time     DATETIME COMMENT '创建时间',
    update_time     DATETIME COMMENT '更新时间',
    UNIQUE KEY uk_config_key (config_key)
) COMMENT 'AI服务配置表';

-- 初始化配置
INSERT INTO ai_config (config_key, config_value, config_desc) VALUES
('ai_service_url', 'http://localhost:8000', 'AI服务地址'),
('callback_secret', 'your-secret-key', '回调签名密钥'),
('alert_threshold_phone', '10', '玩手机告警阈值(秒)'),
('alert_threshold_sleep', '10', '睡觉告警阈值(秒)');
```

### AI服务数据模型扩展

#### 入场离场事件模型
```python
class EntryExitEvent(BaseModel):
    event_type: Literal["entry", "exit"]
    person_id: int
    timestamp: float
    current_count: int
    entry_count: int
    exit_count: int
```

#### 抓拍记录模型
```python
class SnapshotRecord(BaseModel):
    snapshot_id: str
    session_id: str
    person_id: int
    alert_type: str
    timestamp: float
    image_path: str
    bbox: List[int]
```

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: 摄像头配置CRUD Round-Trip

*For any* valid camera configuration data, saving it to the database and then querying it back SHALL return equivalent data with all fields preserved.

**Validates: Requirements 1.2, 1.3, 1.6**

### Property 2: 摄像头配置导入导出 Round-Trip

*For any* set of camera configurations, exporting to Excel and then importing from that Excel file SHALL result in equivalent camera records in the database.

**Validates: Requirements 1.8, 1.9**

### Property 3: 检测结果格式有效性

*For any* detection result returned by AI_Service, the result SHALL contain valid bounding box coordinates (x1 < x2, y1 < y2, all values >= 0) and a positive integer person_id.

**Validates: Requirements 3.1, 3.2**

### Property 4: 行为分析结果有效性

*For any* behavior analysis result, the behavior_type SHALL be one of the defined types (sleeping, using_phone, normal, unknown), the confidence SHALL be in range [0, 1], and the description_cn SHALL match the predefined mapping for the behavior_type.

**Validates: Requirements 4.2, 4.3, 4.4**

### Property 5: 入场离场计数一致性

*For any* monitoring session, the following invariants SHALL hold:
- current_count = entry_count - exit_count (at any point)
- current_count >= 0
- peak_count >= current_count
- entry_count >= peak_count

**Validates: Requirements 5.1, 5.2, 5.3, 5.6**

### Property 6: 抓拍记录生命周期

*For any* snapshot record, after saving the snapshot image and record, the image SHALL be accessible via the returned path. After deleting the record, both the database record and the image file SHALL no longer exist.

**Validates: Requirements 6.3, 6.5, 6.7**

### Property 7: 告警生命周期

*For any* alert triggered by violation behavior exceeding the threshold, the alert SHALL be saved to the database with status "pending", and after handling, the status SHALL be updated to the specified value with handler and handle_time recorded.

**Validates: Requirements 7.1, 7.2, 7.5**

### Property 8: 违规事件报告完整性

*For any* violation report generated after a monitoring session ends, the report SHALL contain: session reference, camera reference, monitor duration, total alerts count, breakdown by alert type, and entry/exit statistics that match the session's final stats.

**Validates: Requirements 8.1, 8.2**

### Property 9: 回调签名验证

*For any* callback request from AI_Service, if the HMAC-SHA256 signature in the X-Callback-Signature header matches the computed signature using the configured secret, the request SHALL be processed; otherwise, it SHALL be rejected with 401 status.

**Validates: Requirements 9.5**

## Error Handling

### AI服务错误处理

| 错误场景 | 错误码 | 处理方式 |
|----------|--------|----------|
| 视频流连接失败 | STREAM_CONNECT_FAILED | 返回错误信息，前端显示重试按钮 |
| 视频流中断 | STREAM_DISCONNECTED | 自动重连3次，失败后通知前端 |
| 模型加载失败 | MODEL_LOAD_FAILED | 记录日志，返回服务不可用 |
| 会话数达到上限 | MAX_SESSIONS_REACHED | 返回429状态码 |

### 管理后台错误处理

| 错误场景 | 错误码 | 处理方式 |
|----------|--------|----------|
| AI服务不可用 | AI_SERVICE_UNAVAILABLE | 返回503，前端显示服务状态 |
| 摄像头被占用 | CAMERA_IN_USE | 返回400，提示摄像头正在监控中 |
| 回调签名无效 | INVALID_SIGNATURE | 返回401，记录安全日志 |
| 数据库操作失败 | DB_ERROR | 返回500，记录错误日志 |

### 前端错误处理

- WebSocket断开：自动重连，显示连接状态
- API请求失败：显示错误提示，提供重试选项
- 视频加载失败：显示占位图，提供刷新按钮

## Testing Strategy

### 测试类型

1. **单元测试**
   - AI服务：检测器、分析器、会话管理器
   - 后端：Service层业务逻辑、数据转换
   - 前端：组件渲染、状态管理

2. **属性测试 (Property-Based Testing)**
   - 使用 Hypothesis (Python) 进行AI服务属性测试
   - 使用 JUnit + jqwik (Java) 进行后端属性测试
   - 每个属性测试运行至少100次迭代

3. **集成测试**
   - AI服务与管理后台的API集成
   - WebSocket通信测试
   - 回调机制测试

4. **端到端测试**
   - 完整监控流程测试
   - 告警触发和处理流程

### 测试框架

| 项目 | 测试框架 | 属性测试库 |
|------|----------|------------|
| AI服务 | pytest | hypothesis |
| 后端 | JUnit 5 | jqwik |
| 前端 | Vitest | fast-check |

### 属性测试标注格式

每个属性测试必须包含注释引用设计文档中的属性：

```python
# Feature: ai-realtime-monitoring, Property 5: 入场离场计数一致性
# Validates: Requirements 5.1, 5.2, 5.3, 5.6
@given(st.lists(st.sampled_from(["entry", "exit"]), min_size=1))
def test_entry_exit_count_consistency(events):
    ...
```

```java
// Feature: ai-realtime-monitoring, Property 1: 摄像头配置CRUD Round-Trip
// Validates: Requirements 1.2, 1.3, 1.6
@Property
void cameraCrudRoundTrip(@ForAll @Valid CameraConfig config) {
    ...
}
```
