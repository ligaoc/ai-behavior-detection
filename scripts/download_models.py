#!/usr/bin/env python
"""
模型下载脚本 - 下载 YOLO 和 VLM 模型
使用国内镜像加速下载
支持多种 VLM 模型切换
"""
import os
import sys
import argparse

# 设置 HuggingFace 镜像（国内加速）
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"

# 支持的 VLM 模型
VLM_MODELS = {
    "qwen2-vl": {
        "name": "Qwen/Qwen2-VL-2B-Instruct",
        "cache_name": "models--Qwen--Qwen2-VL-2B-Instruct",
        "size": "约 4GB",
        "gated": False
    },
    "minicpm-v": {
        "name": "openbmb/MiniCPM-V-2_6",
        "cache_name": "models--openbmb--MiniCPM-V-2_6",
        "size": "约 15GB",
        "gated": True  # 需要 HuggingFace 授权
    }
}


def download_yolo():
    """下载 YOLO11 模型"""
    from ultralytics import YOLO
    
    model_path = "yolo11n.pt"
    if os.path.exists(model_path):
        print(f"[跳过] YOLO 模型已存在: {model_path}")
        return
    
    print("[下载] YOLO11n 模型...")
    YOLO("yolo11n.pt")
    print("[完成] YOLO 模型下载成功")


def download_vlm(model_key: str = "qwen2-vl"):
    """下载 VLM 模型"""
    from huggingface_hub import snapshot_download
    
    if model_key not in VLM_MODELS:
        print(f"[错误] 不支持的模型: {model_key}")
        print(f"[提示] 支持的模型: {', '.join(VLM_MODELS.keys())}")
        return
    
    model_info = VLM_MODELS[model_key]
    model_name = model_info["name"]
    cache_dir = os.path.expanduser("~/.cache/huggingface/hub")
    
    # 检查是否已下载
    if os.path.exists(os.path.join(cache_dir, model_info["cache_name"])):
        print(f"[跳过] {model_key} 模型已存在")
        return
    
    if model_info["gated"]:
        print(f"[警告] {model_key} 是受限模型，需要先在 HuggingFace 申请访问权限")
        print(f"[提示] 访问 https://huggingface.co/{model_name} 申请")
        print(f"[提示] 然后运行: huggingface-cli login")
    
    print(f"[下载] {model_key} 模型: {model_name}")
    print(f"[提示] 使用 hf-mirror.com 镜像加速")
    print(f"[提示] 模型 {model_info['size']}，请耐心等待...")
    
    snapshot_download(
        repo_id=model_name,
        resume_download=True,
        local_dir_use_symlinks=False
    )
    print(f"[完成] {model_key} 模型下载成功")


def main():
    parser = argparse.ArgumentParser(description="下载 AI 行为检测所需模型")
    parser.add_argument(
        "--vlm", 
        type=str, 
        default="qwen2-vl",
        choices=list(VLM_MODELS.keys()),
        help="选择 VLM 模型 (默认: qwen2-vl)"
    )
    parser.add_argument(
        "--all-vlm",
        action="store_true",
        help="下载所有 VLM 模型"
    )
    args = parser.parse_args()
    
    print("=" * 50)
    print("模型下载")
    print("=" * 50)
    
    # 下载 YOLO
    try:
        download_yolo()
    except Exception as e:
        print(f"[警告] YOLO 下载失败: {e}")
    
    # 下载 VLM
    if args.all_vlm:
        for model_key in VLM_MODELS:
            try:
                download_vlm(model_key)
            except Exception as e:
                print(f"[警告] {model_key} 下载失败: {e}")
    else:
        try:
            download_vlm(args.vlm)
        except Exception as e:
            print(f"[警告] {args.vlm} 下载失败: {e}")
            print("[提示] 可稍后手动下载，首次运行时也会自动下载")
    
    print("=" * 50)
    print("模型下载完成")
    print("=" * 50)


if __name__ == "__main__":
    main()
