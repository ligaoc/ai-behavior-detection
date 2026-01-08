# Requirements Document

## Introduction

本功能为 AI 行为检测服务提供工厂视频监控管理平台对接能力。系统作为独立的视频分析服务，接收来自监控平台的视频流（RTSP/HTTP）或视频文件，进行实时流式分析，并通过 WebSocket 实时推送检测结果和告警信息。同时提供一个基于 Vue 的简易监控前端（monitoring 目录），用于演示和测试对接效果。

核心定位：
- 本服务只负责视频流分析，不负责摄像头管理
- 支持流式实时分析，返回带时间戳的检测结果
- 通过 WebSocket 实时推送告警和检测数据

## Glossary

- **Video_Stream**: 视频流，可以是 RTSP 流、HTTP 流或本地视频文件
- **Stream_Session**: 流式分析会话，代表一个正在进行的视频分析任务
- **WebSocket_Client**: 通过 WebSocket 连接接收实时检测结果的客户端
- **Alert**: 告警信息，当检测到违规行为（如玩手机、睡觉）超过阈值时触发
- **Detection_Result**: 单帧检测结果，包含时间戳、人员列表和行为信息
- **Monitoring_Platform**: 工厂视频监控管理平台，作为本服务的调用方
- **Vue_Frontend**: 基于 Vue 的简易监控前端，用于演示对接效果

## Requirements

### Requirement 1: 流式视频分析接口

**User Story:** As a 监控平台开发者, I want to 提交视频流地址启动实时分析, so that 我可以对工厂监控视频进行实时行为检测。

#### Acceptance Criteria

1. WHEN 监控平台提交视频流地址（RTSP/HTTP/文件路径）THEN the System SHALL 创建流式分析会话并返回 session_id
2. WHEN 流式分析会话创建成功 THEN the System SHALL 立即开始逐帧分析视频流
3. WHEN 视频流地址无效或无法连接 THEN the System SHALL 返回明确的错误信息和错误码
4. WHEN 监控平台请求停止分析 THEN the System SHALL 终止会话并释放资源
5. WHEN 视频流中断或结束 THEN the System SHALL 自动关闭会话并通知客户端

### Requirement 2: WebSocket 实时推送

**User Story:** As a 监控平台开发者, I want to 通过 WebSocket 接收实时检测结果, so that 我可以在前端实时展示人员行为状态。

#### Acceptance Criteria

1. WHEN 客户端建立 WebSocket 连接并订阅会话 THEN the System SHALL 开始推送该会话的检测结果
2. WHEN 每帧分析完成 THEN the System SHALL 通过 WebSocket 推送包含时间戳的检测结果
3. WHEN 检测结果推送 THEN the System SHALL 包含 ISO 8601 格式的时间戳、帧索引、人员列表和行为信息
4. WHEN 触发告警条件 THEN the System SHALL 立即通过 WebSocket 推送告警消息
5. WHEN WebSocket 连接断开 THEN the System SHALL 继续分析但停止向该客户端推送

### Requirement 3: 告警机制

**User Story:** As a 监控平台开发者, I want to 接收实时告警通知, so that 我可以及时发现并处理违规行为。

#### Acceptance Criteria

1. WHEN 人员玩手机行为持续超过配置阈值 THEN the System SHALL 生成告警并推送
2. WHEN 人员睡觉行为持续超过配置阈值 THEN the System SHALL 生成告警并推送
3. WHEN 告警生成 THEN the System SHALL 包含告警类型、人员ID、持续时间、开始时间戳和告警消息
4. WHEN 同一人员同一行为已告警 THEN the System SHALL 不重复发送相同告警
5. WHEN 人员行为恢复正常 THEN the System SHALL 重置该人员的告警状态

### Requirement 4: 会话管理接口

**User Story:** As a 监控平台开发者, I want to 管理多个视频分析会话, so that 我可以同时监控多路视频。

#### Acceptance Criteria

1. WHEN 监控平台查询会话列表 THEN the System SHALL 返回所有活跃会话的状态信息
2. WHEN 监控平台查询单个会话 THEN the System SHALL 返回该会话的详细状态和统计信息
3. WHEN 会话状态查询 THEN the System SHALL 包含会话ID、视频源、运行时长、已处理帧数和当前人员数
4. WHEN 监控平台请求停止会话 THEN the System SHALL 优雅关闭会话并返回最终统计

### Requirement 5: 检测结果数据格式

**User Story:** As a 监控平台开发者, I want to 获取结构化的检测结果数据, so that 我可以方便地解析和展示检测信息。

#### Acceptance Criteria

1. WHEN 检测结果返回 THEN the System SHALL 包含 ISO 8601 格式的时间戳字段
2. WHEN 检测结果返回 THEN the System SHALL 包含会话ID、帧索引、视频时间戳
3. WHEN 检测到人员 THEN the System SHALL 返回人员ID、边界框坐标、行为类型、置信度和中文描述
4. WHEN 返回告警信息 THEN the System SHALL 包含告警ID、告警类型、严重级别、持续时间和告警消息

### Requirement 6: Vue 监控前端

**User Story:** As a 系统集成开发者, I want to 使用简易的 Vue 前端测试对接效果, so that 我可以验证 API 功能并作为对接参考。

#### Acceptance Criteria

1. WHEN 前端启动 THEN the System SHALL 提供视频源输入界面
2. WHEN 用户输入视频源并启动分析 THEN the Frontend SHALL 调用后端 API 创建分析会话
3. WHEN 分析会话创建成功 THEN the Frontend SHALL 建立 WebSocket 连接接收实时数据
4. WHEN 接收到检测结果 THEN the Frontend SHALL 实时展示人员列表和行为状态
5. WHEN 接收到告警消息 THEN the Frontend SHALL 以醒目方式展示告警信息
6. WHEN 用户停止分析 THEN the Frontend SHALL 调用 API 关闭会话并断开 WebSocket

### Requirement 7: 配置管理

**User Story:** As a 监控平台开发者, I want to 配置检测规则和告警阈值, so that 我可以根据实际需求调整系统行为。

#### Acceptance Criteria

1. WHEN 创建分析会话 THEN the System SHALL 支持自定义告警阈值参数
2. WHEN 未指定告警阈值 THEN the System SHALL 使用默认配置值
3. WHEN 查询系统配置 THEN the System SHALL 返回当前支持的行为类型和默认阈值
4. WHEN 配置参数无效 THEN the System SHALL 返回参数校验错误信息
