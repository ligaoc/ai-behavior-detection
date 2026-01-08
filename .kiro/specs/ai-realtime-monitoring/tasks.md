# Implementation Plan: AI实时监测管理

## Overview

本实现计划将 AI 实时监测管理模块分为三个主要部分：AI服务增强、管理后台集成、前端开发。按照依赖关系，先完成 AI 服务的增强功能，再开发后端集成，最后完成前端页面。

## Tasks

- [x] 1. AI服务增强 - 入场离场统计功能
  - [x] 1.1 实现入场离场检测器 (EntryExitDetector)
    - 在 `src/stream/` 目录下创建 `entry_exit_detector.py`
    - 实现基于跟踪ID的入场检测（新ID首次出现）
    - 实现基于消失时间的离场检测（ID消失超过阈值）
    - 维护当前人数、入场总数、离场总数、峰值人数统计
    - _Requirements: 5.1, 5.2, 5.3, 5.6_
  - [ ]* 1.2 编写入场离场计数一致性属性测试
    - **Property 5: 入场离场计数一致性**
    - **Validates: Requirements 5.1, 5.2, 5.3, 5.6**
  - [x] 1.3 集成入场离场检测到 StreamAnalyzer
    - 修改 `src/stream/stream_analyzer.py`
    - 在检测循环中调用 EntryExitDetector
    - 通过 WebSocket 推送入场离场事件
    - _Requirements: 5.4_

- [x] 2. AI服务增强 - 抓拍图片管理功能
  - [x] 2.1 实现抓拍管理器 (SnapshotManager)
    - 在 `src/stream/` 目录下创建 `snapshot_manager.py`
    - 实现视频帧截取和保存功能
    - 在图片上绘制边界框和违规标注
    - 生成唯一的 snapshot_id 和存储路径
    - _Requirements: 6.1, 6.2, 6.3_
  - [ ]* 2.2 编写抓拍记录生命周期属性测试
    - **Property 6: 抓拍记录生命周期**
    - **Validates: Requirements 6.3, 6.5, 6.7**
  - [x] 2.3 添加抓拍图片 API 接口
    - 在 `src/api/` 目录下创建 `snapshot_router.py`
    - 实现 GET /api/v1/snapshots/{snapshot_id} 获取图片
    - 实现 DELETE /api/v1/snapshots/{snapshot_id} 删除图片
    - 实现 GET /api/v1/snapshots 列表查询
    - _Requirements: 6.6, 6.7_

- [x] 3. AI服务增强 - 告警回调机制
  - [x] 3.1 实现回调管理器 (CallbackManager)
    - 在 `src/stream/` 目录下创建 `callback_manager.py`
    - 实现 HMAC-SHA256 签名生成
    - 实现异步 HTTP 回调发送
    - 支持重试机制（失败重试3次）
    - _Requirements: 6.4, 7.1_
  - [ ]* 3.2 编写回调签名验证属性测试
    - **Property 9: 回调签名验证**
    - **Validates: Requirements 9.5**
  - [x] 3.3 集成回调到告警流程
    - 修改 `src/stream/alert_manager.py`
    - 告警触发时调用 CallbackManager 发送回调
    - 同时触发抓拍并在回调中包含 snapshot_id
    - _Requirements: 7.1, 6.4_

- [x] 4. AI服务增强 - 会话配置扩展
  - [x] 4.1 扩展会话配置支持回调参数
    - 修改 `src/api/stream_schemas.py` 添加回调配置字段
    - 修改 `src/stream/session_manager.py` 支持回调配置
    - _Requirements: 9.5_
  - [x] 4.2 实现视频流连接测试接口
    - 在 `src/api/stream_router.py` 添加 POST /api/v1/stream/test-connection
    - 尝试连接视频流并返回流信息（分辨率、帧率）
    - _Requirements: 1.4_
  - [x] 4.3 扩展会话结束返回统计信息
    - 修改停止会话接口返回入场离场统计
    - _Requirements: 5.6_

- [x] 5. Checkpoint - AI服务增强完成
  - 确保所有 AI 服务测试通过
  - 验证 API 文档 (http://localhost:8000/docs) 更新
  - 如有问题请询问用户

- [x] 6. 管理后台 - 数据库表和实体类
  - [x] 6.1 创建数据库表
    - 在 `basic-platform/script/sql/` 目录下创建 `ai_monitor.sql`
    - 包含 ai_camera, ai_monitor_session, ai_alert, ai_violation_report, ai_config 表
    - 同时提供 MySQL 和 Oracle 版本
    - _Requirements: 1.2, 6.5, 7.2, 8.1_
  - [x] 6.2 创建实体类和 Mapper
    - 在 `basic-modules/basic-oa/` 下创建 `ai` 包
    - 创建 AiCamera, AiMonitorSession, AiAlert, AiViolationReport, AiConfig 实体类
    - 创建对应的 Mapper 接口
    - _Requirements: 1.2_

- [x] 7. 管理后台 - 摄像头配置管理
  - [x] 7.1 实现摄像头 Service 层
    - 创建 AiCameraService 接口和实现类
    - 实现 CRUD 操作
    - 实现导入导出功能
    - _Requirements: 1.2, 1.3, 1.6, 1.7, 1.8, 1.9_
  - [ ]* 7.2 编写摄像头配置 CRUD 属性测试
    - **Property 1: 摄像头配置CRUD Round-Trip**
    - **Validates: Requirements 1.2, 1.3, 1.6**
  - [ ]* 7.3 编写摄像头配置导入导出属性测试
    - **Property 2: 摄像头配置导入导出 Round-Trip**
    - **Validates: Requirements 1.8, 1.9**
  - [x] 7.4 实现摄像头 Controller 层
    - 创建 AiCameraController
    - 实现 RESTful API 接口
    - 集成 AI 服务测试连接功能
    - _Requirements: 1.1, 1.4, 1.5_

- [x] 8. 管理后台 - AI服务集成层
  - [x] 8.1 实现 AI 服务客户端
    - 创建 AiServiceClient 类
    - 封装 HTTP 调用（创建会话、停止会话、测试连接）
    - 实现连接状态检查
    - _Requirements: 9.1, 9.3, 9.4_
  - [x] 8.2 实现回调接收接口
    - 创建 AiCallbackController
    - 实现签名验证
    - 处理告警、抓拍、入场离场事件
    - _Requirements: 9.5_
  - [x] 8.3 实现图片代理接口
    - 在 AiCallbackController 中添加图片代理
    - 从 AI 服务获取图片并返回
    - _Requirements: 9.6_

- [x] 9. 管理后台 - 监控会话管理
  - [x] 9.1 实现监控会话 Service 层
    - 创建 AiMonitorService 接口和实现类
    - 实现开始监控（调用 AI 服务创建会话）
    - 实现停止监控（调用 AI 服务停止会话，保存统计）
    - _Requirements: 2.2, 2.8_
  - [x] 9.2 实现监控会话 Controller 层
    - 创建 AiMonitorController
    - 实现开始/停止监控接口
    - 实现会话列表和统计接口
    - _Requirements: 2.1_

- [x] 10. 管理后台 - 告警和报告管理
  - [x] 10.1 实现告警 Service 层
    - 创建 AiAlertService 接口和实现类
    - 实现告警保存（从回调接收）
    - 实现告警处理（更新状态）
    - 实现告警配置管理
    - _Requirements: 7.2, 7.5, 7.6_
  - [ ]* 10.2 编写告警生命周期属性测试
    - **Property 7: 告警生命周期**
    - **Validates: Requirements 7.1, 7.2, 7.5**
  - [x] 10.3 实现报告 Service 层
    - 创建 AiReportService 接口和实现类
    - 实现报告自动生成（监控结束时）
    - 实现报告查询和统计
    - 实现 PDF 导出
    - _Requirements: 8.1, 8.2, 8.5, 8.6_
  - [ ]* 10.4 编写违规事件报告完整性属性测试
    - **Property 8: 违规事件报告完整性**
    - **Validates: Requirements 8.1, 8.2**
  - [x] 10.5 实现告警和报告 Controller 层
    - 创建 AiAlertController 和 AiReportController
    - 实现 RESTful API 接口
    - _Requirements: 7.4, 8.3, 8.4_

- [x] 11. 管理后台 - WebSocket 推送
  - [x] 11.1 实现 WebSocket 消息推送
    - 创建 AiMonitorWebSocketService
    - 接收 AI 服务回调消息并转发到前端
    - 推送告警消息到前端
    - _Requirements: 2.3, 7.3_

- [x] 12. Checkpoint - 管理后台开发完成
  - 确保所有后端测试通过
  - 验证 API 文档 (Swagger) 更新
  - 如有问题请询问用户

- [x] 13. 前端 - 摄像头配置页面
  - [x] 13.1 创建摄像头配置页面组件
    - 在 `views/oa/ai/camera/` 目录下创建页面
    - 实现摄像头列表展示（表格）
    - 实现新增/编辑弹窗
    - 实现删除确认
    - _Requirements: 1.1, 1.2, 1.6, 1.7_
  - [x] 13.2 实现测试连接和导入导出功能
    - 添加测试连接按钮和状态显示
    - 实现 Excel 导入导出
    - _Requirements: 1.4, 1.8, 1.9_
  - [x] 13.3 创建摄像头配置 API 接口
    - 在 `api/oa/ai/` 目录下创建 `camera.ts`
    - 封装摄像头相关 API 调用
    - _Requirements: 1.1_

- [x] 14. 前端 - 实时监控页面
  - [x] 14.1 创建实时监控页面组件
    - 在 `views/oa/ai/monitor/` 目录下创建页面
    - 实现监控统计卡片（在线摄像头、会话数、异常事件）
    - 实现摄像头选择和开始/停止监控
    - _Requirements: 2.1, 2.2, 2.8_
  - [x] 14.2 实现视频播放组件
    - 创建 VideoPlayer 组件
    - 支持 RTSP/RTMP/HTTP 流播放（使用 flv.js 或 hls.js）
    - 实现多路视频布局（2x2、3x3）
    - 实现全屏功能
    - _Requirements: 2.4, 2.6, 2.7_
  - [x] 14.3 实现检测结果叠加显示
    - 在视频上叠加 Canvas 层
    - 绘制人员边界框和 ID 标识
    - 显示行为标签（违规用红色）
    - _Requirements: 2.5, 4.5, 4.6_
  - [x] 14.4 实现 WebSocket 连接和消息处理
    - 建立 WebSocket 连接接收实时数据
    - 处理检测结果更新画面
    - 处理入场离场事件更新统计
    - _Requirements: 2.3, 5.5_
  - [x] 14.5 实现告警弹窗提示
    - 接收告警消息显示弹窗
    - 显示违规人员、类型、持续时间、抓拍图片
    - _Requirements: 7.3_

- [x] 15. 前端 - 违规记录和报告页面
  - [x] 15.1 创建告警记录页面
    - 在 `views/oa/ai/alert/` 目录下创建页面
    - 实现告警列表（支持筛选）
    - 实现告警处理功能
    - 实现抓拍图片查看
    - _Requirements: 7.4, 6.6_
  - [x] 15.2 创建事件报告页面
    - 在 `views/oa/ai/report/` 目录下创建页面
    - 实现报告列表
    - 实现报告详情查看
    - 实现 PDF 导出
    - _Requirements: 8.3, 8.4, 8.5_
  - [x] 15.3 实现统计分析图表
    - 使用 ECharts 实现违规类型分布饼图
    - 实现违规趋势折线图
    - 实现会议室违规排行
    - _Requirements: 8.6_

- [x] 16. 前端 - 菜单和路由配置
  - [x] 16.1 添加菜单配置
    - 在系统菜单中添加 AI 实时监测管理菜单
    - 包含：摄像头配置、实时监控、告警记录、事件报告
    - _Requirements: 1.1, 2.1, 7.4, 8.3_
  - [x] 16.2 配置路由
    - 在 router 中添加对应路由配置
    - _Requirements: 1.1_

- [x] 17. Checkpoint - 前端开发完成
  - 确保所有前端页面正常工作
  - 验证与后端 API 集成
  - 如有问题请询问用户

- [x] 18. 集成测试和文档
  - [ ] 18.1 端到端集成测试
    - 测试完整监控流程
    - 测试告警触发和处理
    - 测试报告生成
    - _Requirements: All_
  - [x] 18.2 更新开发进度报告
    - 更新 `开发进度报告.md` 中 2.9 模块状态为已完成
    - _Requirements: All_

## Notes

- 任务标记 `*` 的为可选测试任务，可根据时间跳过
- 每个 Checkpoint 任务用于验证阶段性成果
- 属性测试使用 hypothesis (Python) 和 jqwik (Java)
- 前端视频播放可能需要根据实际摄像头格式调整技术方案
