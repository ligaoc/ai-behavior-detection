# Implementation Plan

- [x] 1. 项目初始化和基础配置




  - [ ] 1.1 创建项目目录结构和配置文件
    - 创建 src/、tests/、configs/ 目录
    - 创建 requirements.txt 和 pyproject.toml


    - 创建配置文件 config.yaml（模型路径、抽帧间隔等）
    - _Requirements: 6.1, 7.2, 7.3_
  - [ ] 1.2 定义核心数据模型
    - 实现 Detection、TrackedPerson、BehaviorResult、FrameResult、PersonResult 数据类
    - 实现 JSON 序列化/反序列化方法




    - _Requirements: 7.4_
  - [ ]* 1.3 编写属性测试：数据模型序列化 round-trip
    - **Property 15: 模块输出数据结构一致性**
    - **Validates: Requirements 7.4**

- [ ] 2. 视频输入模块
  - [ ] 2.1 实现 VideoReader 类
    - 使用 OpenCV 读取本地视频文件
    - 实现帧迭代器接口
    - 实现 get_fps()、get_total_frames()、release() 方法




    - 支持 MP4、AVI、MOV 格式
    - _Requirements: 1.1, 1.2, 1.4_
  - [ ]* 2.2 编写属性测试：视频读取有效性
    - **Property 1: 视频读取有效性**
    - **Validates: Requirements 1.1**
  - [ ]* 2.3 编写属性测试：无效输入错误处理
    - **Property 2: 无效输入错误处理**




    - **Validates: Requirements 1.3**

- [ ] 3. 人员检测模块
  - [ ] 3.1 实现 PersonDetector 类
    - 加载 YOLO11 模型（ultralytics）
    - 实现 detect() 方法，返回 Detection 列表
    - 过滤非人体检测结果（class_id = 0）
    - 支持置信度阈值配置
    - _Requirements: 2.1_
  - [x]* 3.2 编写属性测试：检测结果有效性

    - **Property 3: 检测结果有效性**
    - **Validates: Requirements 2.1**





- [ ] 4. 人员跟踪模块
  - [ ] 4.1 实现 PersonTracker 类
    - 集成 ByteTrack 跟踪算法
    - 实现 update() 方法，返回 TrackedPerson 列表
    - 维护 person_id 的连续性




    - 实现 reset() 方法
    - _Requirements: 2.2, 2.3, 2.4, 2.5_
  - [ ]* 4.2 编写属性测试：Person_ID 唯一性
    - **Property 4: Person_ID 唯一性**
    - **Validates: Requirements 2.2, 2.5**
  - [ ]* 4.3 编写属性测试：Person_ID 连续性
    - **Property 5: Person_ID 连续性**
    - **Validates: Requirements 2.3**

- [ ] 5. Checkpoint - 确保所有测试通过
  - Ensure all tests pass, ask the user if questions arise.

- [x] 6. 图像裁剪工具




  - [ ] 6.1 实现 crop_person_image() 函数
    - 根据检测框裁剪人员区域
    - 处理边界情况（框超出图像范围）
    - 返回裁剪后的图像数组
    - _Requirements: 3.1_
  - [ ]* 6.2 编写属性测试：图像裁剪正确性
    - **Property 6: 图像裁剪正确性**
    - **Validates: Requirements 3.1**

- [ ] 7. 行为分析模块
  - [x] 7.1 实现 BehaviorAnalyzer 类

    - 加载 Qwen3-VL-8B 模型（transformers/vllm）




    - 实现 analyze() 方法，返回 BehaviorResult
    - 设计行为识别 prompt（睡觉、玩手机、正常、未知）
    - 实现 generate_description() 方法生成中文描述
    - _Requirements: 3.2, 3.3, 3.4, 4.1, 4.2, 4.3_
  - [x]* 7.2 编写属性测试：行为类型有效性


    - **Property 7: 行为类型有效性**
    - **Validates: Requirements 3.4**
  - [ ]* 7.3 编写属性测试：中文描述包含 Person_ID
    - **Property 8: 中文描述包含 Person_ID**
    - **Validates: Requirements 4.1**
  - [ ]* 7.4 编写属性测试：多人描述数量一致性
    - **Property 9: 多人描述数量一致性**
    - **Validates: Requirements 4.4**

- [ ] 8. 检测流水线
  - [x] 8.1 实现 DetectionPipeline 类




    - 整合 VideoReader、PersonDetector、PersonTracker、BehaviorAnalyzer
    - 实现抽帧采样逻辑（YOLO 每帧，VLM 按配置间隔）
    - 实现 process_video() 方法
    - 实现 process_frame() 方法
    - _Requirements: 6.1, 6.2, 6.3_




  - [ ]* 8.2 编写属性测试：YOLO 检测帧数一致性
    - **Property 13: YOLO 检测帧数一致性**


    - **Validates: Requirements 6.2**
  - [x]* 8.3 编写属性测试：抽帧间隔配置范围


    - **Property 14: 抽帧间隔配置范围**
    - **Validates: Requirements 6.3, 6.4**

- [ ] 9. Checkpoint - 确保所有测试通过
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 10. API 服务模块
  - [ ] 10.1 实现 FastAPI 服务
    - 创建 FastAPI 应用
    - 实现 POST /api/v1/detect 端点
    - 实现 GET /api/v1/status/{task_id} 端点
    - 实现 GET /api/v1/result/{task_id} 端点
    - 定义请求/响应模型（Pydantic）
    - _Requirements: 5.1, 5.2, 5.3_
  - [ ] 10.2 实现错误处理中间件
    - 统一错误响应格式
    - 记录错误日志
    - _Requirements: 5.4_
  - [ ]* 10.3 编写属性测试：API 响应 JSON 有效性
    - **Property 10: API 响应 JSON 有效性**
    - **Validates: Requirements 5.2**
  - [ ]* 10.4 编写属性测试：API 响应字段完整性
    - **Property 11: API 响应字段完整性**
    - **Validates: Requirements 5.3**
  - [ ]* 10.5 编写属性测试：错误响应标准化
    - **Property 12: 错误响应标准化**
    - **Validates: Requirements 5.4**

- [ ] 11. 配置管理
  - [ ] 11.1 实现配置加载模块
    - 支持 YAML 配置文件
    - 支持模型路径配置（YOLO、VLM）
    - 支持抽帧间隔配置
    - 支持置信度阈值配置
    - 实现配置验证和默认值回退
    - _Requirements: 6.1, 6.3, 6.4, 7.2, 7.3_

- [ ] 12. 主程序入口
  - [ ] 12.1 实现命令行入口
    - 支持命令行参数（视频路径、配置文件路径）
    - 支持直接运行检测
    - _Requirements: 1.1_
  - [ ] 12.2 实现 API 服务启动脚本
    - 支持 uvicorn 启动
    - 支持端口配置
    - _Requirements: 5.1_

- [ ] 13. Final Checkpoint - 确保所有测试通过
  - Ensure all tests pass, ask the user if questions arise.
