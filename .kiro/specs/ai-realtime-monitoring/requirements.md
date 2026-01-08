# Requirements Document

## Introduction

本需求文档定义了电力公司会议监控一体化平台中 **AI实时监测管理** 模块的功能需求。该模块通过集成独立的 AI 视频分析服务（yolo+本地模型项目）与管理后台（ai-video-surveillance项目），实现会议现场的实时监控、人体检测、行为识别、违规抓拍和事件报告等功能。

## Glossary

- **AI_Service**: 基于 YOLO11 + VLM 的独立 AI 视频分析服务，提供 RESTful API 和 WebSocket 接口
- **Admin_Backend**: Spring Boot 管理后台服务，负责业务数据管理和 AI 服务集成
- **Frontend**: Vue3 + Element Plus 前端应用，提供用户界面
- **Camera**: 会议室监控摄像头设备，提供 RTSP/RTMP/HTTP 视频流
- **Monitor_Session**: 一次完整的视频流分析会话，从开始监控到停止监控
- **Detection_Record**: 单帧检测结果记录，包含检测到的人员和行为信息
- **Alert**: 违规告警，当检测到违规行为持续超过阈值时触发
- **Violation_Report**: 违规事件报告，汇总一次监控会话中的违规情况
- **Snapshot**: 违规抓拍图片，检测到违规行为时自动截取的画面

## Requirements

### Requirement 1: 摄像头配置管理

**User Story:** As a 监控管理员, I want to 配置和管理会议室摄像头信息, so that 系统可以连接摄像头进行视频分析。

#### Acceptance Criteria

1. WHEN 管理员访问摄像头配置页面 THEN THE Frontend SHALL 显示摄像头列表，包含名称、编号、所属会议室、状态信息
2. WHEN 管理员新增摄像头 THEN THE Admin_Backend SHALL 保存摄像头基本信息（名称、编号、所属会议室、位置描述、型号、IP地址）
3. WHEN 管理员配置流媒体参数 THEN THE Admin_Backend SHALL 保存视频流地址（支持RTSP/RTMP/HTTP格式）、分辨率、帧率配置
4. WHEN 管理员点击测试连接 THEN THE AI_Service SHALL 尝试连接视频流并返回连接状态（成功/失败及错误原因）
5. WHEN 摄像头连接状态变化 THEN THE Admin_Backend SHALL 更新摄像头状态（在线/离线）并记录状态变更时间
6. WHEN 管理员编辑摄像头信息 THEN THE Admin_Backend SHALL 更新摄像头配置并验证数据完整性
7. WHEN 管理员删除摄像头 THEN THE Admin_Backend SHALL 检查是否有进行中的监控会话，若有则阻止删除
8. WHEN 管理员导入摄像头配置 THEN THE Admin_Backend SHALL 解析Excel文件并批量创建摄像头记录
9. WHEN 管理员导出摄像头配置 THEN THE Admin_Backend SHALL 生成包含所有摄像头信息的Excel文件

### Requirement 2: 在线实时监控

**User Story:** As a 监控管理员, I want to 实时查看多路视频监控画面, so that 我可以监控会议现场情况。

#### Acceptance Criteria

1. WHEN 管理员进入实时监控页面 THEN THE Frontend SHALL 显示监控统计信息（在线摄像头数量、当前监控会话数、今日异常事件数）
2. WHEN 管理员选择摄像头开始监控 THEN THE Admin_Backend SHALL 调用 AI_Service 创建分析会话并返回 WebSocket 连接地址
3. WHEN 分析会话创建成功 THEN THE Frontend SHALL 建立 WebSocket 连接接收实时检测结果
4. WHEN 视频流连接成功 THEN THE Frontend SHALL 在监控视图中显示实时视频画面
5. WHEN 检测到人员 THEN THE Frontend SHALL 在视频画面上叠加显示人员边界框和ID标识
6. WHEN 管理员选择多路视频 THEN THE Frontend SHALL 支持同时显示多路视频画面（2x2、3x3布局）
7. WHEN 管理员点击全屏 THEN THE Frontend SHALL 将选中的视频画面全屏显示
8. WHEN 管理员停止监控 THEN THE Admin_Backend SHALL 调用 AI_Service 停止分析会话并保存会话统计信息
9. IF 视频流连接失败 THEN THE Frontend SHALL 显示错误提示并提供重试选项

### Requirement 3: 人体检测

**User Story:** As a 监控管理员, I want to 实时检测会议现场人员, so that 我可以了解会议室人员情况。

#### Acceptance Criteria

1. WHEN AI_Service 接收到视频帧 THEN THE AI_Service SHALL 使用 YOLO 模型检测画面中的所有人体
2. WHEN 检测到人体 THEN THE AI_Service SHALL 返回每个人员的边界框坐标和跟踪ID
3. WHEN 同一人员在连续帧中出现 THEN THE AI_Service SHALL 保持该人员的跟踪ID不变
4. WHEN 人员离开画面后重新出现 THEN THE AI_Service SHALL 尝试通过外观特征重新识别并恢复原ID
5. WHEN 检测结果生成 THEN THE AI_Service SHALL 通过 WebSocket 实时推送检测结果到前端

### Requirement 4: 行为识别

**User Story:** As a 监控管理员, I want to 识别会议人员的行为状态, so that 我可以发现违规行为。

#### Acceptance Criteria

1. WHEN AI_Service 检测到人员 THEN THE AI_Service SHALL 使用 VLM 模型分析该人员的行为状态
2. WHEN 分析完成 THEN THE AI_Service SHALL 返回行为类型（玩手机/睡觉/正常）和置信度
3. WHEN 行为类型为玩手机 THEN THE AI_Service SHALL 返回中文描述"正在玩手机"
4. WHEN 行为类型为睡觉 THEN THE AI_Service SHALL 返回中文描述"疑似在睡觉"
5. WHEN 行为识别结果生成 THEN THE Frontend SHALL 在对应人员边界框旁显示行为标签
6. WHEN 检测到违规行为 THEN THE Frontend SHALL 使用醒目颜色（红色）标识该人员

### Requirement 5: 入场离场统计

**User Story:** As a 监控管理员, I want to 统计会议人员的入场和离场情况, so that 我可以了解会议出勤情况。

#### Acceptance Criteria

1. WHEN 监控会话开始 THEN THE AI_Service SHALL 初始化人员计数器为0
2. WHEN 新人员首次出现在画面中 THEN THE AI_Service SHALL 记录入场事件并增加当前人数
3. WHEN 已跟踪人员离开画面超过设定时间 THEN THE AI_Service SHALL 记录离场事件并减少当前人数
4. WHEN 入场或离场事件发生 THEN THE AI_Service SHALL 通过 WebSocket 推送事件通知
5. WHEN 前端收到入场离场事件 THEN THE Frontend SHALL 更新实时人数显示并记录事件日志
6. WHEN 监控会话结束 THEN THE AI_Service SHALL 返回入场总人次、离场总人次、峰值人数统计

### Requirement 6: 违规抓拍

**User Story:** As a 监控管理员, I want to 自动抓拍违规行为画面, so that 我可以保留违规证据。

#### Acceptance Criteria

1. WHEN 检测到违规行为（玩手机/睡觉）持续超过告警阈值 THEN THE AI_Service SHALL 自动截取当前视频帧
2. WHEN 抓拍图片生成 THEN THE AI_Service SHALL 在图片上标注违规人员边界框和行为类型
3. WHEN 抓拍完成 THEN THE AI_Service SHALL 保存图片到本地存储并返回图片访问路径
4. WHEN 抓拍事件发生 THEN THE AI_Service SHALL 通过回调接口通知 Admin_Backend
5. WHEN Admin_Backend 收到抓拍通知 THEN THE Admin_Backend SHALL 保存抓拍记录（时间、位置、违规类型、图片路径、关联会议）
6. WHEN 管理员查看抓拍图片 THEN THE Frontend SHALL 从 AI_Service 获取并显示图片
7. WHEN 管理员删除抓拍记录 THEN THE Admin_Backend SHALL 同时删除数据库记录和调用 AI_Service 删除图片文件
8. WHEN 管理员导出抓拍记录 THEN THE Admin_Backend SHALL 生成包含抓拍信息和图片的压缩包

### Requirement 7: 告警管理

**User Story:** As a 监控管理员, I want to 接收和管理违规告警, so that 我可以及时处理违规事件。

#### Acceptance Criteria

1. WHEN 违规行为持续时间超过配置阈值 THEN THE AI_Service SHALL 生成告警并通过回调接口推送到 Admin_Backend
2. WHEN Admin_Backend 收到告警 THEN THE Admin_Backend SHALL 保存告警记录并通过 WebSocket 推送到前端
3. WHEN 前端收到告警 THEN THE Frontend SHALL 显示告警弹窗提示（包含人员ID、违规类型、持续时间、抓拍图片）
4. WHEN 管理员查看告警列表 THEN THE Frontend SHALL 显示所有告警记录，支持按时间、类型、会议室筛选
5. WHEN 管理员处理告警 THEN THE Admin_Backend SHALL 更新告警状态（待处理/已处理/已忽略）并记录处理人和处理时间
6. WHEN 管理员配置告警阈值 THEN THE Admin_Backend SHALL 保存玩手机和睡觉的告警时间阈值（默认10秒）

### Requirement 8: 事件报告

**User Story:** As a 监控管理员, I want to 生成和管理违规事件报告, so that 我可以汇总分析违规情况。

#### Acceptance Criteria

1. WHEN 监控会话结束 THEN THE Admin_Backend SHALL 自动生成该会话的违规事件报告
2. WHEN 报告生成 THEN THE Admin_Backend SHALL 包含会议信息、监控时长、违规次数、违规类型分布、抓拍图片列表
3. WHEN 管理员查看报告列表 THEN THE Frontend SHALL 显示所有报告，支持按时间、会议室、违规数量筛选
4. WHEN 管理员查看报告详情 THEN THE Frontend SHALL 显示完整报告内容和关联的抓拍图片
5. WHEN 管理员导出报告 THEN THE Admin_Backend SHALL 生成 PDF 格式的报告文件
6. WHEN 管理员查看统计分析 THEN THE Frontend SHALL 显示违规事件统计图表（违规类型分布饼图、违规趋势折线图、会议室违规排行）

### Requirement 9: AI服务集成

**User Story:** As a 系统管理员, I want to 配置和管理AI服务连接, so that 管理后台可以正常调用AI分析功能。

#### Acceptance Criteria

1. WHEN 系统启动 THEN THE Admin_Backend SHALL 从配置文件读取 AI_Service 地址并验证连接
2. WHEN AI_Service 不可用 THEN THE Admin_Backend SHALL 记录错误日志并在管理界面显示服务状态异常
3. WHEN 管理员配置AI服务地址 THEN THE Admin_Backend SHALL 保存配置并测试连接
4. WHEN 调用AI服务失败 THEN THE Admin_Backend SHALL 返回友好错误提示并支持重试
5. WHEN AI_Service 推送告警回调 THEN THE Admin_Backend SHALL 验证回调签名并处理告警数据
6. WHEN 需要获取抓拍图片 THEN THE Admin_Backend SHALL 代理请求到 AI_Service 并返回图片数据
