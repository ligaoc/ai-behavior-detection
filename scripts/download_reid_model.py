"""
下载 ReID 模型用于目标跟踪。
支持从国内镜像下载，解决 Google Drive 访问问题。
"""
import os
import sys
import urllib.request
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


# ReID 模型下载链接（国内镜像 + Google Drive 备用）
REID_MODEL_URLS = {
    "osnet_x0_25_msmt17.pt": {
        # HuggingFace 镜像（国内可访问）
        "hf_mirror": "https://hf-mirror.com/pinto0309/boxmot/resolve/main/osnet_x0_25_msmt17.pt",
        # ModelScope 镜像
        "modelscope": "https://modelscope.cn/models/pinto0309/boxmot/resolve/master/osnet_x0_25_msmt17.pt",
        # Google Drive（需要科学上网）
        "gdrive": "https://drive.google.com/uc?id=1sSwXSUlj4_tHZequ_iZ8w_Jh0VaRQMqF",
    },
    "osnet_x1_0_msmt17.pt": {
        "hf_mirror": "https://hf-mirror.com/pinto0309/boxmot/resolve/main/osnet_x1_0_msmt17.pt",
        "gdrive": "https://drive.google.com/uc?id=1vduhq5DpN2q1g4fYEZfPI17MJeh9qyrA",
    },
    "lmbn_n_cuhk03_d.pt": {
        "hf_mirror": "https://hf-mirror.com/pinto0309/boxmot/resolve/main/lmbn_n_cuhk03_d.pt",
        "gdrive": "https://drive.google.com/uc?id=1vyJCQKPqJPwBby_FaKK5NxmM3H-Qs7KI",
    },
}


def download_with_progress(url: str, dest_path: Path) -> bool:
    """带进度条下载文件"""
    try:
        print(f"正在从 {url} 下载...")
        
        def progress_hook(count, block_size, total_size):
            percent = int(count * block_size * 100 / total_size) if total_size > 0 else 0
            print(f"\r下载进度: {percent}%", end="", flush=True)
        
        urllib.request.urlretrieve(url, dest_path, reporthook=progress_hook)
        print()  # 换行
        return True
    except Exception as e:
        print(f"\n下载失败: {e}")
        return False


def download_reid_model(model_name: str = "osnet_x0_25_msmt17.pt", use_mirror: bool = True):
    """
    下载 ReID 模型。
    
    Args:
        model_name: 模型名称
        use_mirror: 是否优先使用国内镜像
    
    可用模型:
    - osnet_x0_25_msmt17.pt (轻量级，推荐，~3MB)
    - osnet_x1_0_msmt17.pt (标准版，~8MB)
    - lmbn_n_cuhk03_d.pt (更轻量，~1MB)
    """
    models_dir = project_root / "models"
    models_dir.mkdir(exist_ok=True)
    
    model_path = models_dir / model_name
    
    if model_path.exists():
        print(f"✓ 模型已存在: {model_path}")
        return str(model_path)
    
    print(f"正在下载 ReID 模型: {model_name}")
    print(f"目标路径: {model_path}")
    
    # 获取下载链接
    urls = REID_MODEL_URLS.get(model_name, {})
    
    if not urls:
        print(f"未找到模型 {model_name} 的下载链接")
        print("将在首次使用时由 BoxMOT 自动下载")
        return None
    
    # 尝试下载顺序：国内镜像优先
    if use_mirror:
        download_order = ["hf_mirror", "modelscope", "gdrive"]
    else:
        download_order = ["gdrive", "hf_mirror", "modelscope"]
    
    for source in download_order:
        url = urls.get(source)
        if not url:
            continue
        
        print(f"\n尝试从 {source} 下载...")
        
        if source == "gdrive":
            # Google Drive 需要使用 gdown
            try:
                import gdown
                gdown.download(url, str(model_path), quiet=False)
                if model_path.exists():
                    print(f"✓ 模型下载成功: {model_path}")
                    return str(model_path)
            except Exception as e:
                print(f"gdown 下载失败: {e}")
                continue
        else:
            # 直接 HTTP 下载
            if download_with_progress(url, model_path):
                if model_path.exists() and model_path.stat().st_size > 0:
                    print(f"✓ 模型下载成功: {model_path}")
                    return str(model_path)
                else:
                    model_path.unlink(missing_ok=True)
    
    print("\n所有下载源均失败，将在首次使用时由 BoxMOT 自动下载")
    return None


def list_available_models():
    """列出可用的 ReID 模型"""
    models = {
        "osnet_x0_25_msmt17.pt": "OSNet x0.25 (轻量级，推荐，~3MB)",
        "osnet_x1_0_msmt17.pt": "OSNet x1.0 (标准版，~8MB)",
        "lmbn_n_cuhk03_d.pt": "LightMBN (更轻量，~1MB)",
        "mobilenetv2_x1_4_msmt17.pt": "MobileNetV2 (~14MB)",
        "resnet50_msmt17.pt": "ResNet50 (~94MB)",
        "clip_market1501.pt": "CLIP (重型，效果最好，~400MB)",
    }
    
    print("\n可用的 ReID 模型:")
    print("-" * 60)
    for name, desc in models.items():
        has_mirror = "✓" if name in REID_MODEL_URLS else " "
        print(f"  {has_mirror} {name:<35} {desc}")
    print("-" * 60)
    print("✓ 表示支持国内镜像下载")
    print("\n推荐使用 osnet_x0_25_msmt17.pt，平衡了速度和精度")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="下载 ReID 模型")
    parser.add_argument(
        "--model",
        type=str,
        default="osnet_x0_25_msmt17.pt",
        help="模型名称"
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="列出可用模型"
    )
    parser.add_argument(
        "--no-mirror",
        action="store_true",
        help="不使用国内镜像"
    )
    
    args = parser.parse_args()
    
    if args.list:
        list_available_models()
    else:
        download_reid_model(args.model, use_mirror=not args.no_mirror)
