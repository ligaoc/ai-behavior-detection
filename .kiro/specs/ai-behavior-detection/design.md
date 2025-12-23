# Design Document

## Overview

本系统是一个基于 YOLO11 + Qwen3-VL-8B 的 AI 行为检测服务，采用流水线架构处理视频流。系统分为三个核心层：视频输入层、检测跟踪层、行为理解层，通过标准化数据结构进行模块间通信。

**技术栈：**
- Python 3.10+
- YOLO11 (ultralytics) - 人体检测与跟踪
- Qwen3-VL-8B (transformers/vllm) - 行为理解与中文描述
- FastAPI - RESTful API 服务
- OpenCV - 视频处理

**硬件要求：**
- GPU: RTX 5060 Ti 16GB（或同等显存）
- 显存分配：YOLO ~2-3GB，Qwen3-VL-8B (INT4) ~6-8GB

## Architecture

```mermaid
flowchart TB
    subgraph Input["视频输入层"]
        A[本地视频文件] --> B[VideoReader]
        B --> C[帧提取器]
    end
    
    subgraph Detection["检测跟踪层"]
        C --> D[YOLO11 检测器]
        D --> E[ByteTrack 跟踪器]
        E --> F[人员裁剪器]
    end
    
    subgraph Understanding["行为理解层"]
        F --> G{抽帧采样器}
        G -->|采样帧| H[Qwen3-VL-8B]
        H --> I[行为分类器]
        I --> J[中文描述生成器]
    end
    
    subgraph Output["输出层"]
        J --> K[结果聚合器]
        K --> L[JSON 响应]
    end
    
    subgraph API["API 服务层"]
        M[FastAPI Server] --> A
        L --> M
    end
```

## Components and Interfaces

### 1. VideoReader（视频读取器）

**职责：** 读取本地视频文件，提供帧迭代接口

```python
class VideoReader:
    def __init__(self, video_path: str)
    def __iter__(self) -> Iterator[Frame]
    def get_fps(self) -> float
    def get_total_frames(self) -> int
    def release(self) -> None
```

### 2. PersonDetector（人员检测器）

**职责：** 使用 YOLO11 检测视频帧中的人体

```python
class PersonDetector:
    def __init__(self, model_path: str, confidence: float = 0.5)
    def detect(self, frame: np.ndarray) -> List[Detection]
```

### 3. PersonTracker（人员跟踪器）

**职责：** 使用 ByteTrack 维护人员 ID 的连续性

```python
class PersonTracker:
    def __init__(self)
    def update(self, detections: List[Detection]) -> List[TrackedPerson]
    def reset(self) -> None
```

### 4. BehaviorAnalyzer（行为分析器）

**职责：** 使用 Qwen3-VL-8B 分析人员行为

```python
class BehaviorAnalyzer:
    def __init__(self, model_name: str, device: str = "cuda")
    def analyze(self, person_image: np.ndarray) -> BehaviorResult
    def generate_description(self, person_id: int, behavior: str) -> str
```

### 5. DetectionPipeline（检测流水线）

**职责：** 协调各组件完成端到端检测

```python
class DetectionPipeline:
    def __init__(self, config: PipelineConfig)
    def process_video(self, video_path: str) -> List[FrameResult]
    def process_frame(self, frame: np.ndarray, frame_idx: int) -> FrameResult
```

### 6. APIServer（API 服务）

**职责：** 提供 RESTful API 接口

```python
# FastAPI endpoints
POST /api/v1/detect - 提交视频检测任务
GET /api/v1/status/{task_id} - 查询任务状态
GET /api/v1/result/{task_id} - 获取检测结果
```

## Data Models

### Detection（检测结果）

```python
@dataclass
class Detection:
    bbox: Tuple[int, int, int, int]  # x1, y1, x2, y2
    confidence: float
    class_id: int  # 0 = person
```

### TrackedPerson（跟踪人员）

```python
@dataclass
class TrackedPerson:
    person_id: int
    bbox: Tuple[int, int, int, int]
    confidence: float
    is_new: bool  # 是否新进入画面
```

### BehaviorResult（行为结果）

```python
@dataclass
class BehaviorResult:
    behavior_type: str  # "sleeping", "using_phone", "normal", "unknown"
    confidence: float
    description_cn: str  # 中文描述
```

### FrameResult（帧检测结果）

```python
@dataclass
class FrameResult:
    frame_idx: int
    timestamp: float
    persons: List[PersonResult]

@dataclass
class PersonResult:
    person_id: int
    bbox: Tuple[int, int, int, int]
    behavior: BehaviorResult
```

### DetectionResponse（API 响应）

```python
@dataclass
class DetectionResponse:
    task_id: str
    video_path: str
    total_frames: int
    fps: float
    results: List[FrameResult]
    summary: Dict[int, str]  # person_id -> 最终行为描述
```



## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

基于需求分析，以下是系统需要满足的正确性属性：

### Property 1: 视频读取有效性

*For any* 有效的视频文件路径，VideoReader 读取后返回的帧数应大于 0，且每帧应为有效的图像数组（非空、正确的维度）。

**Validates: Requirements 1.1**

### Property 2: 无效输入错误处理

*For any* 不存在的文件路径或不支持的文件格式，系统应抛出明确的异常或返回错误信息，而不是崩溃或返回空结果。

**Validates: Requirements 1.3**

### Property 3: 检测结果有效性

*For any* 输入的视频帧，YOLO 检测器返回的每个 Detection 对象应包含有效的边界框（x1 < x2, y1 < y2，且在图像范围内）和置信度（0 到 1 之间）。

**Validates: Requirements 2.1**

### Property 4: Person_ID 唯一性

*For any* 单帧检测结果中的多个 TrackedPerson，每个 person_id 应互不相同。

**Validates: Requirements 2.2, 2.5**

### Property 5: Person_ID 连续性

*For any* 连续的两帧检测结果，如果同一人员（基于 IoU 重叠度 > 0.5）在两帧中都被检测到，则其 person_id 应保持一致。

**Validates: Requirements 2.3**

### Property 6: 图像裁剪正确性

*For any* 检测框 (x1, y1, x2, y2) 和原始帧图像，裁剪后的图像尺寸应等于 (x2-x1, y2-y1)，且像素值与原始区域一致。

**Validates: Requirements 3.1**

### Property 7: 行为类型有效性

*For any* BehaviorAnalyzer 返回的 BehaviorResult，behavior_type 应属于预定义集合 {"sleeping", "using_phone", "normal", "unknown"}。

**Validates: Requirements 3.4**

### Property 8: 中文描述包含 Person_ID

*For any* 生成的中文描述字符串，应包含对应的 Person_ID 数字。

**Validates: Requirements 4.1**

### Property 9: 多人描述数量一致性

*For any* 包含 N 个人员的帧检测结果，生成的描述列表长度应等于 N。

**Validates: Requirements 4.4**

### Property 10: API 响应 JSON 有效性

*For any* API 请求（无论成功或失败），响应应为有效的 JSON 格式。

**Validates: Requirements 5.2**

### Property 11: API 响应字段完整性

*For any* 成功的检测结果响应，应包含 task_id、video_path、total_frames、fps、results 字段，且 results 中每个元素应包含 frame_idx、timestamp、persons 字段。

**Validates: Requirements 5.3**

### Property 12: 错误响应标准化

*For any* API 错误响应，应包含 error_code 和 error_message 字段。

**Validates: Requirements 5.4**

### Property 13: YOLO 检测帧数一致性

*For any* 处理的视频，YOLO 检测处理的帧数应等于视频的总帧数（保证跟踪连续性）。

**Validates: Requirements 6.2**

### Property 14: 抽帧间隔配置范围

*For any* 抽帧间隔配置值，如果在 [0.5, 5.0] 秒范围内则应被接受，否则应使用默认值 1.0 秒。

**Validates: Requirements 6.3, 6.4**

### Property 15: 模块输出数据结构一致性

*For any* 检测模块输出的数据，应能被序列化为 JSON 并反序列化回原始数据结构（round-trip 一致性）。

**Validates: Requirements 7.4**

## Error Handling

### 视频输入错误

| 错误类型 | 错误码 | 处理方式 |
|---------|--------|---------|
| 文件不存在 | VIDEO_NOT_FOUND | 返回错误信息，终止处理 |
| 格式不支持 | UNSUPPORTED_FORMAT | 返回错误信息，终止处理 |
| 文件损坏 | CORRUPTED_FILE | 返回错误信息，终止处理 |

### 检测错误

| 错误类型 | 错误码 | 处理方式 |
|---------|--------|---------|
| 模型加载失败 | MODEL_LOAD_ERROR | 记录日志，抛出异常 |
| GPU 内存不足 | GPU_OOM | 尝试降低 batch size，或回退到 CPU |
| 检测超时 | DETECTION_TIMEOUT | 跳过当前帧，继续处理 |

### VLM 推理错误

| 错误类型 | 错误码 | 处理方式 |
|---------|--------|---------|
| 模型加载失败 | VLM_LOAD_ERROR | 记录日志，抛出异常 |
| 推理超时 | VLM_TIMEOUT | 返回 "unknown" 行为，继续处理 |
| 输出解析失败 | VLM_PARSE_ERROR | 返回 "unknown" 行为，记录日志 |

## Testing Strategy

### 单元测试

使用 pytest 框架进行单元测试：

1. **VideoReader 测试**
   - 测试有效视频文件读取
   - 测试无效路径错误处理
   - 测试资源释放

2. **PersonDetector 测试**
   - 测试检测结果格式
   - 测试空帧处理
   - 测试置信度阈值过滤

3. **PersonTracker 测试**
   - 测试 ID 分配
   - 测试 ID 连续性
   - 测试跟踪器重置

4. **BehaviorAnalyzer 测试**
   - 测试行为分类输出格式
   - 测试中文描述生成

### 属性测试

使用 **Hypothesis** 库进行属性测试：

- 每个属性测试运行至少 100 次迭代
- 测试用例通过随机生成器产生
- 每个属性测试需标注对应的正确性属性编号

**属性测试标注格式：**
```python
# **Feature: ai-behavior-detection, Property 1: 视频读取有效性**
@given(...)
def test_video_read_validity(...):
    ...
```

### 集成测试

1. **端到端流水线测试**
   - 使用测试视频验证完整流程
   - 验证输出格式正确性

2. **API 集成测试**
   - 测试 API 端点可用性
   - 测试请求/响应格式

### 测试数据

- 准备包含不同场景的测试视频（单人、多人、遮挡等）
- 准备标注数据用于验证检测准确性
