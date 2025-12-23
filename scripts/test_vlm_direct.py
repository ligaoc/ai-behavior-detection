"""
直接测试 VLM 大模型返回结果
测试视频的第 0, 30, 60 帧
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
TEST_VIDEO = r"D:/商业转化/yolo+本地模型/scripts/test_h264.mp4"

PROMPT = """请分析这张图片中人物的行为状态。

请判断这个人是否处于以下状态之一：
1. sleeping（睡觉）：低头、闭眼、趴桌、头靠在手上等睡觉姿态
2. using_phone（玩手机）：手持手机、低头看屏幕、双手操作手机等
3. normal（正常）：正常坐姿、工作、交谈等正常状态
4. unknown（未知）：无法判断或图片不清晰

请只回复一个单词：sleeping、using_phone、normal 或 unknown"""


def load_model():
    """加载模型"""
    print(f"设备: {DEVICE}")
    print(f"加载模型: {MODEL_NAME}")
    
    processor = AutoProcessor.from_pretrained(MODEL_NAME)
    dtype = torch.float16 if DEVICE == "cuda" else torch.float32
    model = Qwen2VLForConditionalGeneration.from_pretrained(
        MODEL_NAME,
        torch_dtype=dtype,
        device_map=DEVICE if DEVICE == "cuda" else None
    ).eval()
    
    print("模型加载完成")
    return model, processor


def inference(model, processor, image: Image.Image):
    """执行推理"""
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
    
    inputs = processor(
        text=[text],
        images=image_inputs,
        videos=video_inputs,
        padding=True,
        return_tensors="pt"
    ).to(model.device)
    
    t0 = time.perf_counter()
    with torch.no_grad():
        generated_ids = model.generate(
            **inputs,
            max_new_tokens=256,
            temperature=0.7,
            do_sample=True
        )
    gen_time = time.perf_counter() - t0
    
    generated_ids_trimmed = [
        out_ids[len(in_ids):] 
        for in_ids, out_ids in zip(inputs.input_ids, generated_ids)
    ]
    
    response = processor.batch_decode(
        generated_ids_trimmed,
        skip_special_tokens=True,
        clean_up_tokenization_spaces=False
    )[0]
    
    return response, gen_time


def extract_frame(video_path: str, frame_idx: int) -> Image.Image:
    """从视频中截取一帧"""
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"无法打开视频: {video_path}")
    
    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
    ret, frame = cap.read()
    cap.release()
    
    if not ret:
        raise RuntimeError(f"无法读取第 {frame_idx} 帧")
    
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    return Image.fromarray(rgb_frame)


def main():
    print("=" * 60)
    print("直接测试 VLM 大模型返回结果")
    print("=" * 60)
    
    # 加载模型
    model, processor = load_model()
    
    # 获取视频信息
    cap = cv2.VideoCapture(TEST_VIDEO)
    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.release()
    print(f"\n视频信息: FPS={fps}, 总帧数={total_frames}")
    
    # 测试帧列表
    test_frames = [0, 30, 60, 90]
    
    print("\n" + "=" * 60)
    print("开始测试各帧的 VLM 返回结果")
    print("=" * 60)
    
    for frame_idx in test_frames:
        if frame_idx >= total_frames:
            print(f"\n帧 {frame_idx}: 超出视频范围，跳过")
            continue
            
        print(f"\n{'='*40}")
        print(f"测试帧 {frame_idx} (时间: {frame_idx/fps:.2f}s)")
        print(f"{'='*40}")
        
        try:
            # 提取帧
            image = extract_frame(TEST_VIDEO, frame_idx)
            print(f"图片尺寸: {image.size}")
            
            # 保存原始帧用于查看
            image.save(f"scripts/frame_{frame_idx}.png")
            print(f"已保存: scripts/frame_{frame_idx}.png")
            
            # 执行推理
            print("正在推理...")
            response, gen_time = inference(model, processor, image)
            
            print(f"\n>>> VLM 原始返回: <<<")
            print(f"'{response}'")
            print(f"\n推理耗时: {gen_time*1000:.0f}ms")
            
            # 解析行为
            resp_lower = response.lower()
            if "using_phone" in resp_lower or "phone" in resp_lower:
                behavior = "using_phone"
            elif "sleeping" in resp_lower or "sleep" in resp_lower:
                behavior = "sleeping"
            elif "normal" in resp_lower:
                behavior = "normal"
            else:
                behavior = "unknown"
            print(f"解析后行为: {behavior}")
            
        except Exception as e:
            print(f"错误: {e}")
    
    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)


if __name__ == "__main__":
    main()
