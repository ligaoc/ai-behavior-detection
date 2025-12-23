"""
VLM 推理性能测试脚本
用于测试不同配置下的推理速度
"""
import time
import torch
import cv2
from PIL import Image
from transformers import Qwen2VLForConditionalGeneration, AutoProcessor
from qwen_vl_utils import process_vision_info

# 配置
MODEL_NAME = "Qwen/Qwen2-VL-2B-Instruct"
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
TEST_VIDEO = "scripts/test_h264.mp4"  # 测试视频路径

PROMPT = """请分析这张图片中人物的行为状态。
请只回复一个单词：sleeping、using_phone、normal 或 unknown"""

def load_model():
    """加载模型"""
    print(f"设备: {DEVICE}")
    print(f"加载模型: {MODEL_NAME}")
    
    t0 = time.perf_counter()
    processor = AutoProcessor.from_pretrained(MODEL_NAME)
    print(f"  Processor 加载: {time.perf_counter() - t0:.2f}s")
    
    t0 = time.perf_counter()
    dtype = torch.float16 if DEVICE == "cuda" else torch.float32
    model = Qwen2VLForConditionalGeneration.from_pretrained(
        MODEL_NAME,
        torch_dtype=dtype,
        device_map=DEVICE if DEVICE == "cuda" else None
    ).eval()
    print(f"  Model 加载: {time.perf_counter() - t0:.2f}s")
    
    return model, processor


def inference(model, processor, image: Image.Image, max_new_tokens: int = 256):
    """执行推理并返回耗时详情"""
    times = {}
    
    # 1. 构建消息
    t0 = time.perf_counter()
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "image", "image": image},
                {"type": "text", "text": PROMPT}
            ]
        }
    ]
    text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    image_inputs, video_inputs = process_vision_info(messages)
    times["preprocess"] = time.perf_counter() - t0
    
    # 2. Tokenize
    t0 = time.perf_counter()
    inputs = processor(
        text=[text],
        images=image_inputs,
        videos=video_inputs,
        padding=True,
        return_tensors="pt"
    ).to(model.device)
    times["tokenize"] = time.perf_counter() - t0
    
    # 3. 生成
    t0 = time.perf_counter()
    with torch.no_grad():
        generated_ids = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            temperature=0.7,
            do_sample=True
        )
    times["generate"] = time.perf_counter() - t0
    
    # 4. 解码
    t0 = time.perf_counter()
    generated_ids_trimmed = [
        out_ids[len(in_ids):] 
        for in_ids, out_ids in zip(inputs.input_ids, generated_ids)
    ]
    response = processor.batch_decode(
        generated_ids_trimmed,
        skip_special_tokens=True,
        clean_up_tokenization_spaces=False
    )[0]
    times["decode"] = time.perf_counter() - t0
    
    times["total"] = sum(times.values())
    return response, times


def test_max_tokens(model, processor, image):
    """测试不同 max_new_tokens 的影响"""
    print("\n=== 测试 max_new_tokens 影响 ===")
    for max_tokens in [16, 32, 64, 128, 256]:
        response, times = inference(model, processor, image, max_tokens)
        print(f"max_tokens={max_tokens:3d}: 总耗时={times['total']*1000:.0f}ms, "
              f"生成={times['generate']*1000:.0f}ms, 响应={response[:30]}")


def test_image_size(model, processor, image):
    """测试不同图片尺寸的影响"""
    print("\n=== 测试图片尺寸影响 ===")
    original_size = image.size
    
    for scale in [0.25, 0.5, 0.75, 1.0]:
        new_size = (int(original_size[0] * scale), int(original_size[1] * scale))
        resized = image.resize(new_size, Image.LANCZOS)
        
        response, times = inference(model, processor, resized, max_new_tokens=32)
        print(f"尺寸={new_size[0]:4d}x{new_size[1]:<4d}: 总耗时={times['total']*1000:.0f}ms, "
              f"tokenize={times['tokenize']*1000:.0f}ms, 生成={times['generate']*1000:.0f}ms, 响应={response[:20]}")


def test_warmup(model, processor, image):
    """测试预热后的稳定性能"""
    print("\n=== 连续推理测试 (预热后) ===")
    # 预热
    inference(model, processor, image, max_new_tokens=32)
    
    times_list = []
    for i in range(5):
        response, times = inference(model, processor, image, max_new_tokens=32)
        times_list.append(times["total"])
        print(f"第 {i+1} 次: {times['total']*1000:.0f}ms - {response[:30]}")
    
    avg = sum(times_list) / len(times_list)
    print(f"平均耗时: {avg*1000:.0f}ms")


def test_image_size_accuracy(model, processor, image):
    """测试不同尺寸下的识别一致性"""
    print("\n=== 测试不同尺寸识别一致性 ===")
    original_size = image.size
    
    results = {}
    for scale in [0.25, 0.5, 0.75, 1.0]:
        new_size = (int(original_size[0] * scale), int(original_size[1] * scale))
        resized = image.resize(new_size, Image.LANCZOS)
        
        # 每个尺寸测试3次
        responses = []
        for _ in range(3):
            response, _ = inference(model, processor, resized, max_new_tokens=32)
            # 提取行为关键词
            resp_lower = response.lower()
            if "using_phone" in resp_lower or "phone" in resp_lower:
                behavior = "using_phone"
            elif "sleeping" in resp_lower or "sleep" in resp_lower:
                behavior = "sleeping"
            elif "normal" in resp_lower:
                behavior = "normal"
            else:
                behavior = "unknown"
            responses.append(behavior)
        
        results[f"{new_size[0]}x{new_size[1]}"] = responses
        print(f"尺寸={new_size[0]:4d}x{new_size[1]:<4d}: {responses}")
    
    return results


def extract_frame_from_video(video_path: str, frame_idx: int = 30) -> Image.Image:
    """从视频中截取一帧"""
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"无法打开视频: {video_path}")
    
    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
    ret, frame = cap.read()
    cap.release()
    
    if not ret:
        raise RuntimeError(f"无法读取第 {frame_idx} 帧")
    
    # BGR -> RGB -> PIL
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    return Image.fromarray(rgb_frame)


def main():
    print("=" * 50)
    print("VLM 推理性能测试")
    print("=" * 50)
    
    # 加载模型
    model, processor = load_model()
    
    # 从视频截取测试图片
    print(f"\n从视频截取测试帧: {TEST_VIDEO}")
    try:
        image = extract_frame_from_video(TEST_VIDEO, frame_idx=30)
        print(f"截取成功，尺寸: {image.size}")
    except Exception as e:
        print(f"截取失败: {e}，使用随机图片")
        import numpy as np
        arr = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        image = Image.fromarray(arr)
    
    # 运行测试
    test_warmup(model, processor, image)
    test_max_tokens(model, processor, image)
    test_image_size(model, processor, image)
    test_image_size_accuracy(model, processor, image)
    
    print("\n" + "=" * 50)
    print("优化建议:")
    print("1. 减少 max_new_tokens 到 32 (只需要一个单词)")
    print("2. 缩小输入图片尺寸 (如 320x240)")
    print("3. 使用 flash_attention_2 加速 (需要安装)")
    print("4. 考虑使用更小的模型或量化版本")
    print("=" * 50)


if __name__ == "__main__":
    main()
