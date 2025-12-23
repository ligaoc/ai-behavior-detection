# AI 行为检测系统

基于 YOLO11 + Qwen3-VL 的人员行为检测服务，用于检测视频中的人员行为（睡觉、玩手机等）。

## 功能特性

- 🎯 **人体检测**: 使用 YOLO11 实时检测视频中的人体
- 🔄 **高精度跟踪**: 使用 BoxMOT + ReID 外观特征，大幅减少 ID 切换
- 🧠 **行为识别**: 支持多种 VLM 模型（Qwen3-VL、Qwen2-VL、MiniCPM-V）
- 🇨🇳 **中文描述**: 生成中文行为描述，如"ID-3 的人员正在玩手机"
- 🔌 **API 服务**: 提供 RESTful API 接口，便于集成

## 跟踪算法

系统集成了 [BoxMOT](https://github.com/mikel-brostrom/boxmot) 库，支持多种 SOTA 跟踪算法：

| 算法 | HOTA↑ | IDF1↑ | 特点 |
|------|-------|-------|------|
| BoTSORT | 69.4 | 81.8 | 最佳综合效果（默认） |
| BoostTrack | 69.3 | 83.2 | 最高 ID 一致性 |
| DeepOCSORT | 67.8 | 80.5 | 深度外观特征 |
| StrongSORT | 68.1 | 80.8 | 稳定可靠 |
| ByteTrack | 67.7 | 79.2 | 最快（仅运动） |

配合 ReID 模型（如 OSNet）可以在场景切换、遮挡后重新识别同一人，大幅减少 ID 切换问题。

## 支持的 VLM 模型

| 模型 | 显存需求 | 特点 |
|------|----------|------|
| Qwen3-VL-4B | ~8GB | 效果好，速度快（推荐） |
| Qwen3-VL-8B | ~16GB | 效果最好 |
| Qwen2-VL-2B | ~6GB | 轻量级，显存小 |
| MiniCPM-V | ~15GB | 需要授权 |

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

# 跟踪器配置
tracker:
  # 跟踪算法: botsort(推荐), deepocsort, strongsort, bytetrack
  type: "botsort"
  # ReID 模型（用于外观特征匹配，减少ID切换）
  reid_weights: "osnet_x0_25_msmt17.pt"
  track_buffer: 60  # 丢失后保留帧数

# VLM 行为分析配置
analyzer:
  # 可选: qwen3-vl, qwen2-vl, minicpm-v
  current_model: "qwen3-vl"
  sample_interval: 1.0  # 秒
  
  models:
    qwen3-vl:
      name: "Qwen/Qwen3-VL-4B-Instruct"  # 推荐，8GB 显存
    qwen3-vl-8b:
      name: "Qwen/Qwen3-VL-8B-Instruct"  # 效果最好，16GB 显存
    qwen2-vl:
      name: "Qwen/Qwen2-VL-2B-Instruct"  # 轻量级，6GB 显存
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
