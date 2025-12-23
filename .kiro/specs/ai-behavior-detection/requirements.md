# Requirements Document

## Introduction

本系统是一个基于 YOLO11 + Qwen3-VL-8B 的 AI 行为检测服务，用于检测视频中的人员行为（睡觉、玩手机等）。系统采用 YOLO11 进行人体检测和跟踪，提供稳定的人员 ID；使用 Qwen3-VL-8B 多模态大模型进行行为理解和中文描述生成。系统设计为模块化服务，便于后续集成到其他产品中。

## Glossary

- **YOLO11**: Ultralytics 最新的目标检测模型，支持实时人体检测和跟踪
- **Qwen3-VL-8B**: 阿里通义千问多模态视觉语言模型，支持图像理解和中文生成
- **ByteTrack**: 多目标跟踪算法，用于维护人员 ID 的连续性
- **Person_ID**: 系统为每个检测到的人员分配的唯一标识符，在视频帧间保持一致
- **行为检测**: 识别人员的特定行为状态，如睡觉、玩手机等
- **抽帧采样**: 从视频流中按固定间隔提取帧进行处理的策略
- **视频流**: 连续的视频帧序列，本系统支持本地视频文件作为输入源

## Requirements

### Requirement 1

**User Story:** As a 系统集成开发者, I want to 输入本地视频文件进行行为检测, so that 我可以在没有摄像头的环境下测试和验证系统功能。

#### Acceptance Criteria

1. WHEN 用户指定本地视频文件路径 THEN the System SHALL 读取视频文件并逐帧处理
2. WHEN 视频文件格式为 MP4、AVI 或 MOV THEN the System SHALL 正确解码并提取视频帧
3. WHEN 视频文件不存在或格式不支持 THEN the System SHALL 返回明确的错误信息
4. WHEN 视频处理完成 THEN the System SHALL 输出处理结果并释放资源

### Requirement 2

**User Story:** As a 系统集成开发者, I want to 检测视频中的所有人员并分配唯一 ID, so that 我可以持续跟踪每个人的行为状态。

#### Acceptance Criteria

1. WHEN 视频帧输入到检测模块 THEN the System SHALL 使用 YOLO11 检测所有人体目标
2. WHEN 检测到人体目标 THEN the System SHALL 使用 ByteTrack 算法分配并维护 Person_ID
3. WHEN 同一人员在连续帧中出现 THEN the System SHALL 保持该人员的 Person_ID 不变
4. WHEN 人员短暂遮挡后重新出现 THEN the System SHALL 尝试恢复原有的 Person_ID
5. WHEN 检测到新人员进入画面 THEN the System SHALL 分配新的唯一 Person_ID

### Requirement 3

**User Story:** As a 系统集成开发者, I want to 识别人员的睡觉和玩手机行为, so that 我可以对特定行为进行监控和告警。

#### Acceptance Criteria

1. WHEN 检测到人员区域 THEN the System SHALL 裁剪该区域图像送入 Qwen3-VL-8B 进行行为分析
2. WHEN 人员处于睡觉状态（低头、闭眼、趴桌等姿态）THEN the System SHALL 识别并标记为"睡觉"行为
3. WHEN 人员正在使用手机（手持手机、低头看屏幕等）THEN the System SHALL 识别并标记为"玩手机"行为
4. WHEN 人员行为无法明确判断 THEN the System SHALL 标记为"正常"或"未知"状态
5. WHEN 大模型推理完成 THEN the System SHALL 在 2 秒内返回行为判断结果

### Requirement 4

**User Story:** As a 系统集成开发者, I want to 获取中文描述的检测结果, so that 我可以直接展示给中文用户或用于后续处理。

#### Acceptance Criteria

1. WHEN 行为检测完成 THEN the System SHALL 生成包含 Person_ID 的中文描述
2. WHEN 检测到玩手机行为 THEN the System SHALL 输出类似"ID-3 的人员正在玩手机"的中文描述
3. WHEN 检测到睡觉行为 THEN the System SHALL 输出类似"ID-5 的人员疑似在睡觉"的中文描述
4. WHEN 同时检测到多人行为 THEN the System SHALL 为每个人员分别生成描述

### Requirement 5

**User Story:** As a 系统集成开发者, I want to 通过 API 接口调用检测服务, so that 我可以方便地将此服务集成到其他产品中。

#### Acceptance Criteria

1. WHEN 服务启动 THEN the System SHALL 提供 RESTful API 接口
2. WHEN 客户端提交视频文件路径 THEN the System SHALL 返回 JSON 格式的检测结果
3. WHEN 检测结果返回 THEN the System SHALL 包含时间戳、Person_ID、行为类型和中文描述字段
4. WHEN API 调用发生错误 THEN the System SHALL 返回标准化的错误响应

### Requirement 6

**User Story:** As a 系统集成开发者, I want to 配置抽帧策略以平衡性能和准确性, so that 我可以根据实际硬件条件调整系统行为。

#### Acceptance Criteria

1. WHEN 系统启动 THEN the System SHALL 支持配置大模型推理的抽帧间隔（默认 1 秒 1 帧）
2. WHEN YOLO 检测运行 THEN the System SHALL 对每帧进行检测以保证跟踪连续性
3. WHEN 抽帧间隔可配置 THEN the System SHALL 支持 0.5 秒到 5 秒范围内的间隔设置
4. WHEN 配置参数无效 THEN the System SHALL 使用默认值并记录警告日志

### Requirement 7

**User Story:** As a 系统集成开发者, I want to 系统具有良好的模块化设计, so that 我可以独立升级或替换检测模块和大模型模块。

#### Acceptance Criteria

1. WHEN 系统架构设计 THEN the System SHALL 将 YOLO 检测模块和 VLM 推理模块解耦
2. WHEN 更换检测模型 THEN the System SHALL 支持通过配置文件切换不同版本的 YOLO 模型
3. WHEN 更换 VLM 模型 THEN the System SHALL 支持通过配置文件切换不同的视觉语言模型
4. WHEN 模块间通信 THEN the System SHALL 使用标准化的数据结构传递检测结果
