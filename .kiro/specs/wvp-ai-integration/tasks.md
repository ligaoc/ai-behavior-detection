# Implementation Plan

## Phase 1: 项目初始化与基础架构

- [x] 1. 创建项目结构和基础配置
  - [x] 1.1 在 `D:\商业转化\整合AI的视频监控管理后台` 创建项目目录结构
    - 创建 backend/、frontend/、docker/、configs/、scripts/、docs/ 目录
    - 初始化 Git 仓库
    - _Requirements: 8.1_
  - [x] 1.2 创建 Python 后端项目骨架
    - 创建 backend/app/ 目录结构
    - 创建 requirements.txt 包含 FastAPI、uvicorn、pydantic、aiosqlite、opencv-python、httpx
    - 创建 backend/app/main.py FastAPI 入口
    - _Requirements: 8.1_
  - [x] 1.3 创建统一配置文件
    - 创建 configs/config.yaml 包含 WVP 连接、AI 参数、告警阈值等配置
    - 创建 backend/app/config.py 配置加载模块
    - _Requirements: 8.5_
  - [x]* 1.4 编写属性测试：配置解析正确性
    - **Property 16: Configuration Parsing and Application**
    - **Validates: Requirements 8.5**


## Phase 2: WVP 平台对接

- [x] 2. 实现 WVP API 客户端
  - [x] 2.1 创建 WVP Client 基础类
    - 实现登录认证获取 token
    - 实现设备列表获取 API
    - 实现通道列表获取 API
    - _Requirements: 1.1, 1.2_
  - [x] 2.2 实现 RTSP 流地址获取
    - 调用 ZLMediaKit API 获取 RTSP 播放地址
    - 支持多种流格式（RTSP/RTMP/HLS）
    - _Requirements: 1.2_
  - [x] 2.3 实现录像列表和回放地址获取
    - 获取指定时间段的录像列表
    - 获取录像回放流地址
    - _Requirements: 4.1_
  - [ ]* 2.4 编写单元测试：WVP Client
    - 使用 mock 测试 API 调用
    - _Requirements: 1.1, 1.2_

- [x] 3. Checkpoint - 确保所有测试通过
  - Ensure all tests pass, ask the user if questions arise.





## Phase 3: RTSP 流管理

- [x] 4. 实现 RTSP 流管理器
  - [x] 4.1 创建 RTSP Stream Manager 类
    - 使用 OpenCV VideoCapture 连接 RTSP 流
    - 实现异步帧读取
    - 实现连接状态监控
    - _Requirements: 1.3_
  - [x] 4.2 实现自动重连机制
    - 检测连接断开
    - 实现指数退避重连策略
    - 最多重试 3 次
    - _Requirements: 1.4, 1.5_
  - [ ]* 4.3 编写属性测试：重连次数限制
    - **Property 1: RTSP Reconnection Attempts**
    - **Validates: Requirements 1.4**

## Phase 4: 实时分析引擎

- [x] 5. 实现实时分析引擎
  - [x] 5.1 创建分析引擎框架
    - 通过 sys.path 引用原 AI 项目的检测模块
    - 封装 DetectionPipeline 调用
    - 实现多摄像头并发分析管理
    - _Requirements: 2.1, 8.2_
  - [x] 5.2 实现帧采样逻辑
    - 根据配置的抽帧间隔选择分析帧
    - 确保 YOLO 检测每帧执行，VLM 按间隔执行
    - _Requirements: 2.3_
  - [ ]* 5.3 编写属性测试：抽帧间隔正确性
    - **Property 3: Frame Sampling Interval Correctness**
    - **Validates: Requirements 2.3**
  - [ ]* 5.4 编写属性测试：行为类型和置信度有效性
    - **Property 4: Behavior Type and Confidence Validity**
    - **Validates: Requirements 2.4**

- [x] 6. Checkpoint - 确保所有测试通过
  - Ensure all tests pass, ask the user if questions arise.

## Phase 5: 告警管理

- [x] 7. 实现告警管理器
  - [x] 7.1 创建 SQLite 数据库和模型
    - 创建 alerts 表
    - 创建 analysis_tasks 表
    - 实现数据库连接管理
    - _Requirements: 3.2_
  - [x] 7.2 实现告警创建和存储
    - 保存告警截图到文件系统
    - 存储告警记录到数据库
    - _Requirements: 3.2_
  - [ ]* 7.3 编写属性测试：告警数据完整性
    - **Property 6: Alert Data Completeness**
    - **Validates: Requirements 3.2**
  - [x] 7.4 实现告警触发逻辑
    - 集成 BehaviorTracker 跟踪行为持续时间
    - 在超过阈值时触发告警
    - _Requirements: 2.5_
  - [ ]* 7.5 编写属性测试：告警触发时机
    - **Property 5: Alert Trigger Timing**
    - **Validates: Requirements 2.5**
  - [x] 7.6 实现告警推送失败重试队列
    - 失败告警入队
    - 定时重试推送
    - _Requirements: 3.5_
  - [ ]* 7.7 编写属性测试：失败告警队列和重试
    - **Property 7: Failed Alert Queue and Retry**
    - **Validates: Requirements 3.5**

- [x] 8. Checkpoint - 确保所有测试通过
  - Ensure all tests pass, ask the user if questions arise.

## Phase 6: API 接口实现

- [x] 9. 实现摄像头管理 API
  - [x] 9.1 实现摄像头列表 API
    - GET /api/cameras 返回所有摄像头
    - 包含 is_analyzing 状态字段
    - _Requirements: 7.1_
  - [ ]* 9.2 编写属性测试：摄像头列表包含分析状态
    - **Property 13: Camera List with Analysis Status**
    - **Validates: Requirements 7.1**

- [x] 10. 实现分析控制 API
  - [x] 10.1 实现开始/停止分析 API
    - POST /api/analysis/start 启动分析
    - POST /api/analysis/stop 停止分析
    - GET /api/analysis/status/{camera_id} 获取状态
    - _Requirements: 7.2, 7.3_
  - [x]* 10.2 编写属性测试：分析状态转换
    - **Property 14: Analysis Start/Stop State Transition**
    - **Validates: Requirements 7.2, 7.3**

- [x] 11. 实现告警查询 API
  - [x] 11.1 实现告警列表和详情 API
    - GET /api/alerts 支持筛选和分页
    - GET /api/alerts/{id} 获取详情
    - PUT /api/alerts/{id}/acknowledge 确认告警
    - _Requirements: 5.4, 7.4_
  - [ ]* 11.2 编写属性测试：告警筛选正确性
    - **Property 11: Alert Filter Correctness**
    - **Validates: Requirements 5.4**
  - [ ]* 11.3 编写属性测试：分页正确性
    - **Property 15: Pagination Correctness**
    - **Validates: Requirements 7.4**

- [x] 12. 实现健康检查 API
  - [x] 12.1 实现健康检查端点
    - GET /api/health 返回所有组件状态
    - 检查 WVP 连接、数据库、AI 模型状态
    - _Requirements: 6.4, 7.5_
  - [ ]* 12.2 编写属性测试：健康检查准确性
    - **Property 12: Health Check Accuracy**
    - **Validates: Requirements 6.4**

- [x] 13. Checkpoint - 确保所有测试通过
  - Ensure all tests pass, ask the user if questions arise.

## Phase 7: 录像分析功能

- [x] 14. 实现录像分析任务管理
  - [x] 14.1 实现录像分析任务创建
    - POST /api/recording/analyze 创建分析任务
    - 返回任务 ID
    - _Requirements: 4.2_
  - [ ]* 14.2 编写属性测试：任务 ID 有效性
    - **Property 8: Task ID Validity**
    - **Validates: Requirements 4.2**
  - [x] 14.3 实现任务进度查询
    - GET /api/recording/task/{task_id} 返回进度
    - 返回已处理帧数和总帧数
    - _Requirements: 4.3_
  - [ ]* 14.4 编写属性测试：进度单调性
    - **Property 9: Progress Monotonicity**
    - **Validates: Requirements 4.3**
  - [x] 14.5 实现分析报告生成
    - 分析完成后生成 JSON 报告
    - 包含所有检测结果和告警
    - _Requirements: 4.4, 4.5_
  - [ ]* 14.6 编写属性测试：报告完整性
    - **Property 10: Report Completeness**
    - **Validates: Requirements 4.4**

- [x] 15. Checkpoint - 确保所有测试通过
  - Ensure all tests pass, ask the user if questions arise.

## Phase 8: WebSocket 实时推送

- [x] 16. 实现 WebSocket 通信
  - [x] 16.1 实现告警 WebSocket 推送
    - WS /ws/alerts 推送新告警
    - 支持多客户端连接
    - _Requirements: 5.3_
  - [x] 16.2 实现检测结果 WebSocket 推送
    - WS /ws/detection/{camera_id} 推送实时检测结果
    - 包含人员位置和行为信息
    - _Requirements: 5.2_

## Phase 9: Docker 部署配置

- [x] 17. 创建 Docker 部署配置
  - [x] 17.1 创建后端 Dockerfile
    - 基于 Python 3.10 镜像
    - 安装依赖和 CUDA 支持
    - _Requirements: 6.1_
  - [x] 17.2 创建 docker-compose.yml
    - 配置 WVP、ZLMediaKit、AI 服务、前端服务
    - 配置网络和卷挂载
    - 配置 GPU 支持
    - _Requirements: 6.1, 6.2_
  - [x] 17.3 创建启动/停止脚本
    - 创建 scripts/start.bat 和 scripts/stop.bat
    - 创建 scripts/start.sh 和 scripts/stop.sh
    - _Requirements: 6.1, 6.5_

## Phase 10: Web 前端（可选）

- [ ]* 18. 创建 Web 前端界面
  - [ ]* 18.1 创建 Vue.js 项目骨架
    - 初始化 Vue 3 + Vite 项目
    - 配置路由和状态管理
    - _Requirements: 5.1_
  - [ ]* 18.2 实现摄像头列表页面
    - 显示所有摄像头缩略图
    - 显示分析状态
    - _Requirements: 5.1_
  - [ ]* 18.3 实现摄像头详情页面
    - 显示视频画面
    - 叠加 AI 检测结果
    - _Requirements: 5.2_
  - [ ]* 18.4 实现告警列表页面
    - 显示告警列表
    - 支持筛选和分页
    - _Requirements: 5.4_
  - [ ]* 18.5 实现配置页面
    - AI 参数配置
    - 告警阈值配置
    - _Requirements: 5.5_

- [ ] 19. Final Checkpoint - 确保所有测试通过
  - Ensure all tests pass, ask the user if questions arise.
