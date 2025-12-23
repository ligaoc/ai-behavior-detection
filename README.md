# AI 行为检测系统

基于 YOLO11 + Qwen3-VL-8B 的人员行为检测服务，用于检测视频中的人员行为（睡觉、玩手机等）。

## 功能特性

- 🎯 **人体检测**: 使用 YOLO11 实时检测视频中的人体
- 🔄 **人员跟踪**: 使用 ByteTrack 算法维护人员 ID 的连续性
- 🧠 **行为识别**: 使用 Qwen3-VL-8B 多模态大模型识别睡觉、玩手机等行为
- 🇨🇳 **中文描述**: 生成中文行为描述，如"ID-3 的人员正在玩手机"
- 🔌 **API 服务**: 提供 RESTful API 接口，便于集成

## 系统要求

- Python 3.10+
- CUDA 11.8+ (推荐)
- GPU 显存 >= 16GB (RTX 5060 Ti 或同等配置)

## 安装

```bash
# 克隆项目
git clone <repository-url>
cd ai-behavior-detection

# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或 venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt
```

## 快速开始

### 命令行检测

```bash
# 检测视频
python -m src.main detect video.mp4

# 指定输出文件
python -m src.main detect video.mp4 -o result.json

# 自定义抽帧间隔
python -m src.main detect video.mp4 -i 0.5
```

### 启动 API 服务

```bash
# 启动服务
python -m src.main serve

# 指定端口
python -m src.main serve -p 8080
```

### API 调用示例

```bash
# 检测视频
curl -X POST "http://localhost:8000/api/v1/detect" \
  -H "Content-Type: application/json" \
  -d '{"video_path": "/path/to/video.mp4"}'
```

## 配置

编辑 `configs/config.yaml` 文件：

```yaml
# YOLO 检测配置
detector:
  model_path: "yolo11n.pt"
  confidence_threshold: 0.5
  device: "cuda"

# VLM 行为分析配置
analyzer:
  model_name: "Qwen/Qwen3-VL-8B"
  sample_interval: 1.0  # 秒
```

## 项目结构

```
ai-behavior-detection/
├── src/
│   ├── api/           # FastAPI 服务
│   ├── analyzers/     # 行为分析模块 (VLM)
│   ├── detectors/     # 检测和跟踪模块 (YOLO)
│   ├── models/        # 数据模型
│   ├── utils/         # 工具函数
│   ├── config.py      # 配置管理
│   ├── pipeline.py    # 检测流水线
│   └── main.py        # 主入口
├── configs/           # 配置文件
├── tests/             # 测试
└── requirements.txt   # 依赖
```

## API 文档

启动服务后访问: http://localhost:8000/docs

## License

MIT
