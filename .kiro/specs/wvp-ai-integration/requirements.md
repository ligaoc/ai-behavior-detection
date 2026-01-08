# Requirements Document

## Introduction

本项目旨在创建一个新的整合项目（位于 `D:\商业转化\整合AI的视频监控管理后台`），将 WVP-GB28181-Pro 视频监控平台与 AI 行为检测系统整合为一个统一的智能工厂监控解决方案。

**项目结构说明：**
- 原有项目保持不变：
  - `D:\商业转化\工厂监控` - WVP 视频监控平台
  - `D:\商业转化\yolo+本地模型` - AI 行为检测系统
- 新建整合项目：
  - `D:\商业转化\整合AI的视频监控管理后台` - 整合后的统一系统

整合后的系统能够：
- 从 WVP 平台获取实时 RTSP 视频流进行 AI 分析
- 对历史录像进行回放分析
- 将 AI 检测到的异常行为（睡觉、玩手机等）推送告警
- 提供统一的 Web 界面进行监控和管理
- 通过 Docker Compose 一键部署所有组件

## Glossary

- **WVP**: WVP-GB28181-Pro，一个基于 GB28181 协议的开源视频监控平台
- **GB28181**: 中国国家标准《安全防范视频监控联网系统信息传输、交换、控制技术要求》
- **RTSP**: Real Time Streaming Protocol，实时流传输协议
- **ZLMediaKit**: WVP 使用的流媒体服务器，提供 RTSP/RTMP/HLS 等协议支持
- **AI Detection Service**: 基于 YOLO + VLM 的人员行为检测服务
- **VLM**: Vision Language Model，视觉语言模型（如 Qwen2-VL）
- **YOLO**: You Only Look Once，实时目标检测算法
- **Alert**: 告警，当检测到异常行为持续超过阈值时触发

## Requirements

### Requirement 1: RTSP 视频流对接

**User Story:** As a 工厂管理员, I want AI 系统能够直接拉取 WVP 平台的实时视频流, so that 我可以对监控画面进行实时行为分析。

#### Acceptance Criteria

1. WHEN AI Detection Service 启动时 THEN THE AI Detection Service SHALL 通过 WVP API 获取可用的摄像头列表
2. WHEN 用户选择一个摄像头进行分析 THEN THE AI Detection Service SHALL 从 ZLMediaKit 获取该摄像头的 RTSP 流地址
3. WHEN AI Detection Service 连接 RTSP 流 THEN THE AI Detection Service SHALL 在 5 秒内建立连接并开始接收视频帧
4. WHEN RTSP 连接断开 THEN THE AI Detection Service SHALL 在 10 秒内自动重连，最多重试 3 次
5. WHEN 重连失败 THEN THE AI Detection Service SHALL 记录错误日志并通知用户

### Requirement 2: 实时行为检测

**User Story:** As a 工厂管理员, I want 系统能够实时检测视频中人员的异常行为, so that 我可以及时发现员工睡觉或玩手机等违规行为。

#### Acceptance Criteria

1. WHEN 视频流正常接收 THEN THE AI Detection Service SHALL 以每秒至少 5 帧的速度进行 YOLO 人体检测
2. WHEN 检测到人体 THEN THE AI Detection Service SHALL 使用跟踪算法为每个人分配唯一 ID
3. WHEN 需要行为分析 THEN THE AI Detection Service SHALL 按配置的抽帧间隔（默认 2 秒）调用 VLM 进行行为识别
4. WHEN VLM 分析完成 THEN THE AI Detection Service SHALL 返回行为类型（sleeping/using_phone/normal/unknown）和置信度
5. WHEN 同一人的异常行为持续超过配置阈值（默认 10 秒） THEN THE AI Detection Service SHALL 触发告警

### Requirement 3: 告警推送与联动

**User Story:** As a 工厂管理员, I want 当检测到异常行为时系统自动推送告警, so that 我可以及时处理违规情况。

#### Acceptance Criteria

1. WHEN 告警触发 THEN THE AI Detection Service SHALL 在 1 秒内将告警信息推送到 WVP 平台
2. WHEN 推送告警 THEN THE AI Detection Service SHALL 包含摄像头 ID、人员 ID、行为类型、持续时间、截图
3. WHEN WVP 平台收到告警 THEN THE WVP Platform SHALL 在告警列表中显示该告警
4. WHEN 用户点击告警 THEN THE WVP Platform SHALL 跳转到对应摄像头的实时画面
5. WHEN 告警推送失败 THEN THE AI Detection Service SHALL 将告警存入本地队列，待连接恢复后重新推送

### Requirement 4: 录像回放分析

**User Story:** As a 工厂管理员, I want 能够对历史录像进行 AI 分析, so that 我可以回顾和审查过去的监控记录。

#### Acceptance Criteria

1. WHEN 用户选择一段历史录像 THEN THE AI Detection Service SHALL 从 WVP 获取录像文件或流地址
2. WHEN 开始分析录像 THEN THE AI Detection Service SHALL 创建异步分析任务并返回任务 ID
3. WHEN 分析进行中 THEN THE AI Detection Service SHALL 提供进度查询接口，返回已处理帧数和总帧数
4. WHEN 分析完成 THEN THE AI Detection Service SHALL 生成包含所有检测结果和告警的分析报告
5. WHEN 分析报告生成 THEN THE AI Detection Service SHALL 将报告存储并提供下载接口

### Requirement 5: 统一 Web 管理界面

**User Story:** As a 工厂管理员, I want 一个统一的 Web 界面来管理监控和 AI 分析, so that 我不需要在多个系统之间切换。

#### Acceptance Criteria

1. WHEN 用户访问管理界面 THEN THE Web Interface SHALL 显示所有摄像头的实时画面缩略图
2. WHEN 用户点击某个摄像头 THEN THE Web Interface SHALL 显示该摄像头的大画面和 AI 检测结果叠加
3. WHEN 有新告警产生 THEN THE Web Interface SHALL 在 2 秒内通过 WebSocket 推送通知给用户
4. WHEN 用户查看告警列表 THEN THE Web Interface SHALL 支持按时间、摄像头、行为类型筛选
5. WHEN 用户配置 AI 参数 THEN THE Web Interface SHALL 提供告警阈值、检测间隔等参数的配置界面

### Requirement 6: 系统部署与配置

**User Story:** As a 系统管理员, I want 整合后的系统能够简单部署, so that 我可以快速搭建智能监控环境。

#### Acceptance Criteria

1. WHEN 执行一键启动脚本 THEN THE Deployment System SHALL 通过 Docker Compose 启动 WVP、ZLMediaKit、AI Detection Service、Web 前端所有组件
2. WHEN 首次启动 THEN THE Deployment System SHALL 自动配置各组件之间的网络连接和环境变量
3. WHEN 配置 WVP 连接信息 THEN THE AI Detection Service SHALL 验证连接并报告状态
4. WHEN 任一组件异常 THEN THE Deployment System SHALL 提供健康检查接口和日志查看功能
5. WHEN 执行停止脚本 THEN THE Deployment System SHALL 优雅关闭所有组件并保存状态

### Requirement 8: 项目结构与代码组织

**User Story:** As a 开发者, I want 整合项目有清晰的代码结构, so that 我可以方便地维护和扩展系统。

#### Acceptance Criteria

1. WHEN 查看项目结构 THEN THE Project SHALL 包含独立的 backend（Python FastAPI）、frontend（Web UI）、docker（部署配置）目录
2. WHEN AI 检测模块需要更新 THEN THE Project SHALL 通过配置引用原有 AI 项目的核心代码，而非复制
3. WHEN WVP 需要更新 THEN THE Project SHALL 通过 Docker 镜像或 Git Submodule 方式引用，保持独立
4. WHEN 添加新功能 THEN THE Project SHALL 遵循模块化设计，各组件通过 API 通信
5. WHEN 配置系统参数 THEN THE Project SHALL 使用统一的配置文件（config.yaml）管理所有组件配置

### Requirement 7: API 接口整合

**User Story:** As a 开发者, I want 系统提供统一的 API 接口, so that 我可以将智能监控功能集成到其他系统。

#### Acceptance Criteria

1. WHEN 调用摄像头列表 API THEN THE API Gateway SHALL 返回所有摄像头及其 AI 分析状态
2. WHEN 调用开始分析 API THEN THE API Gateway SHALL 启动指定摄像头的实时 AI 分析
3. WHEN 调用停止分析 API THEN THE API Gateway SHALL 停止指定摄像头的 AI 分析并释放资源
4. WHEN 调用告警查询 API THEN THE API Gateway SHALL 返回符合条件的告警列表，支持分页
5. WHEN 调用健康检查 API THEN THE API Gateway SHALL 返回所有组件的运行状态
