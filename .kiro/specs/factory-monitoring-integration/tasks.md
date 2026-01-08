# Implementation Plan: Factory Monitoring Integration

## Overview

本实现计划将 AI 行为检测服务扩展为支持流式分析的独立服务，并创建 Vue 前端用于演示对接效果。实现分为后端 API 扩展和前端开发两部分。

## Tasks

- [x] 1. 创建流式分析会话管理模块
  - [x] 1.1 创建 `src/api/stream_schemas.py` 定义请求/响应模型
    - 定义 CreateSessionRequest, SessionResponse, SessionStatusResponse 等 Pydantic 模型
    - 定义 WebSocket 消息模型 WSDetectionMessage, WSAlertMessage 等
    - _Requirements: 5.1, 5.2, 5.3, 5.4_
  - [ ]* 1.2 编写数据模型属性测试
    - **Property 4: Detection Results Contain Required Fields**
    - **Property 5: Person Results Contain Required Fields**
    - **Property 7: Alert Contains Required Fields**
    - **Property 14: Timestamp Format Validation**
    - **Validates: Requirements 2.3, 5.1, 5.2, 5.3, 5.4**
  - [x] 1.3 创建 `src/stream/session_manager.py` 实现会话管理
    - 实现 StreamSession 数据类
    - 实现 SessionManager 类：create_session, get_session, list_sessions, stop_session
    - 实现 WebSocket 客户端管理：add_websocket_client, remove_websocket_client, broadcast_message
    - _Requirements: 1.1, 1.4, 4.1, 4.2, 4.3, 4.4_
  - [ ]* 1.4 编写会话管理属性测试
    - **Property 1: Session Creation Returns Valid Response**
    - **Property 3: Session Stop Terminates Processing**
    - **Property 10: Session List Contains All Active Sessions**
    - **Property 11: Session Status Contains Required Fields**
    - **Validates: Requirements 1.1, 1.2, 1.4, 4.1, 4.2, 4.3, 4.4**

- [x] 2. 实现流式分析引擎
  - [x] 2.1 创建 `src/stream/stream_analyzer.py` 实现流式分析
    - 实现 StreamAnalyzer 类，封装 DetectionPipeline 的流式调用
    - 实现异步帧处理循环
    - 实现 on_frame_result 和 on_alert 回调
    - _Requirements: 1.2, 2.2, 2.4_
  - [x] 2.2 扩展视频源支持
    - 修改 VideoReader 支持 RTSP 和 HTTP 流
    - 实现视频源类型自动检测
    - 实现连接错误处理
    - _Requirements: 1.1, 1.3, 1.5_
  - [ ]* 2.3 编写视频源属性测试
    - **Property 2: Invalid Source Returns Error**
    - **Validates: Requirements 1.3**

- [x] 3. 实现告警管理模块
  - [x] 3.1 创建 `src/stream/alert_manager.py` 实现告警逻辑
    - 实现告警阈值检查
    - 实现告警去重逻辑
    - 实现告警状态重置
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5_
  - [ ]* 3.2 编写告警管理属性测试
    - **Property 6: Alert Triggered When Threshold Exceeded**
    - **Property 8: No Duplicate Alerts**
    - **Property 9: Alert State Resets on Behavior Change**
    - **Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5**

- [x] 4. Checkpoint - 确保后端核心模块测试通过
  - 跳过可选测试，核心模块已完成

- [x] 5. 实现 REST API 端点
  - [x] 5.1 创建 `src/api/stream_router.py` 实现流式分析 API
    - 实现 POST /api/v1/stream/sessions 创建会话
    - 实现 GET /api/v1/stream/sessions 获取会话列表
    - 实现 GET /api/v1/stream/sessions/{session_id} 获取会话详情
    - 实现 DELETE /api/v1/stream/sessions/{session_id} 停止会话
    - 实现 GET /api/v1/stream/config 获取系统配置
    - _Requirements: 1.1, 1.3, 1.4, 4.1, 4.2, 4.3, 4.4, 7.1, 7.2, 7.3, 7.4_
  - [ ]* 5.2 编写配置管理属性测试
    - **Property 12: Custom Thresholds Applied**
    - **Property 13: Default Thresholds Used When Not Specified**
    - **Validates: Requirements 7.1, 7.2**

- [x] 6. 实现 WebSocket 端点
  - [x] 6.1 创建 `src/api/websocket_handler.py` 实现 WebSocket 处理
    - 实现 WS /ws/v1/sessions/{session_id} 端点
    - 实现连接管理和消息推送
    - 实现断开连接处理
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5_
  - [x] 6.2 集成 WebSocket 到主服务
    - 在 server.py 中注册 WebSocket 路由
    - 配置 CORS 支持 WebSocket
    - _Requirements: 2.1_

- [x] 7. 更新主服务入口
  - [x] 7.1 修改 `src/api/server.py` 集成流式分析功能
    - 注册 stream_router
    - 初始化 SessionManager
    - 配置生命周期管理
    - _Requirements: 1.1, 5.1_

- [x] 8. Checkpoint - 确保后端 API 测试通过
  - 后端代码已完成，无语法错误

- [x] 9. 创建 Vue 前端项目结构
  - [x] 9.1 初始化 `monitoring/` Vue 项目
    - 创建 package.json 配置 Vite + Vue 3
    - 创建 vite.config.js 配置代理
    - 创建基础项目结构
    - _Requirements: 6.1_
  - [x] 9.2 创建 `monitoring/src/api/index.js` API 调用封装
    - 封装会话管理 API 调用
    - 封装配置查询 API
    - _Requirements: 6.2_
  - [x] 9.3 创建 `monitoring/src/composables/useWebSocket.js` WebSocket 逻辑
    - 实现 WebSocket 连接管理
    - 实现消息接收和解析
    - 实现自动重连逻辑
    - _Requirements: 6.3_
  - [x] 9.4 创建 `monitoring/src/composables/useSession.js` 会话管理逻辑
    - 实现会话创建/停止逻辑
    - 实现会话状态管理
    - _Requirements: 6.2, 6.6_

- [x] 10. 实现 Vue 前端组件
  - [x] 10.1 创建 `monitoring/src/components/VideoSourceInput.vue`
    - 实现视频源 URL 输入
    - 实现本地文件选择
    - 实现启动/停止按钮
    - _Requirements: 6.1, 6.2, 6.6_
  - [x] 10.2 创建 `monitoring/src/components/SessionStatus.vue`
    - 显示会话状态信息
    - 显示已处理帧数和运行时长
    - _Requirements: 6.3_
  - [x] 10.3 创建 `monitoring/src/components/PersonList.vue`
    - 实时显示检测到的人员列表
    - 显示每个人员的行为状态和持续时间
    - _Requirements: 6.4_
  - [x] 10.4 创建 `monitoring/src/components/AlertPanel.vue`
    - 醒目展示告警信息
    - 支持告警列表滚动
    - _Requirements: 6.5_
  - [x] 10.5 创建 `monitoring/src/components/DetectionLog.vue`
    - 显示检测历史日志
    - 支持日志滚动和清空
    - _Requirements: 6.4_

- [x] 11. 组装 Vue 前端主页面
  - [x] 11.1 创建 `monitoring/src/App.vue` 主页面
    - 组装所有组件
    - 实现整体布局
    - 连接数据流
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 6.6_
  - [x] 11.2 创建 `monitoring/src/main.js` 入口文件
    - 初始化 Vue 应用
    - 配置全局样式
    - _Requirements: 6.1_

- [x] 12. Final Checkpoint - 完整功能测试
  - 启动后端服务: `python run_server.py`
  - 启动前端开发服务器: `cd monitoring && npm install && npm run dev`
  - 测试完整流程：输入视频源 → 创建会话 → 接收数据 → 查看告警 → 停止会话

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- 后端使用 Python + FastAPI，复用现有 DetectionPipeline
- 前端使用 Vue 3 + Vite，保持简洁
- WebSocket 用于实时推送，REST API 用于会话管理
- 所有时间戳使用 ISO 8601 格式
