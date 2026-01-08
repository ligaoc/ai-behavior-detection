"""
Behavior Analyzer module supporting multiple VLM backends.
Supports: Qwen2-VL, Qwen3-VL, MiniCPM-V
"""
from typing import Optional, Dict, Any
from abc import ABC, abstractmethod
import logging
import numpy as np
from PIL import Image

from src.models import BehaviorResult, ErrorResponse, ErrorCodes


logger = logging.getLogger(__name__)

# VLM 输入图片最大尺寸（宽或高），超过会等比缩放
VLM_MAX_IMAGE_SIZE = 512


class BehaviorAnalyzerError(Exception):
    """行为分析错误"""
    def __init__(self, error_code: str, message: str):
        self.error_code = error_code
        self.message = message
        super().__init__(message)
    
    def to_error_response(self) -> ErrorResponse:
        return ErrorResponse(
            error_code=self.error_code,
            error_message=self.message
        )


# 行为类型映射
BEHAVIOR_TYPES = {
    "sleeping": "睡觉",
    "using_phone": "玩手机",
    "normal": "正常",
    "unknown": "未知"
}

# 行为描述模板
BEHAVIOR_DESCRIPTIONS = {
    "sleeping": "ID-{person_id} 的人员疑似在睡觉",
    "using_phone": "ID-{person_id} 的人员正在玩手机",
    "normal": "ID-{person_id} 的人员状态正常",
    "unknown": "ID-{person_id} 的人员行为未知"
}

# 行为识别 Prompt
BEHAVIOR_PROMPT = """请分析这张图片中人物的行为状态。

如果这个人在睡觉或者打瞌睡，请返回一个单词：sleeping
如果这个人在玩手机，请返回一个单词：using_phone
其他情况均返回：一个单词 normal。
"""


class BaseVLMBackend(ABC):
    """VLM 后端基类"""
    
    VALID_BEHAVIORS = {"sleeping", "using_phone", "normal", "unknown"}
    
    def __init__(self, model_name: str, device: str, max_new_tokens: int, temperature: float):
        self.model_name = model_name
        self.device = device
        self.max_new_tokens = max_new_tokens
        self.temperature = temperature
        self._model = None
        self._processor = None
        self._loaded = False
    
    @abstractmethod
    def load_model(self) -> None:
        """加载模型"""
        pass
    
    @abstractmethod
    def inference(self, pil_image: Image.Image, prompt: str) -> str:
        """执行推理"""
        pass
    
    def is_loaded(self) -> bool:
        return self._loaded
    
    def parse_behavior(self, response: str) -> str:
        """解析模型响应，提取行为类型"""
        response_lower = response.lower().strip()
        
        for behavior in self.VALID_BEHAVIORS:
            if behavior in response_lower:
                return behavior
        
        if any(kw in response_lower for kw in ["睡", "sleep", "休息", "打盹"]):
            return "sleeping"
        if any(kw in response_lower for kw in ["手机", "phone", "看屏幕", "玩"]):
            return "using_phone"
        if any(kw in response_lower for kw in ["正常", "normal", "工作", "正在"]):
            return "normal"
        
        return "unknown"


class Qwen2VLBackend(BaseVLMBackend):
    """Qwen2-VL 后端"""
    
    def load_model(self) -> None:
        if self._loaded:
            return
        
        try:
            import torch
            
            # 在 import transformers 之前，patch _patch_mistral_regex 中的检查
            # 直接 patch tokenization_utils_base 模块中的 model_info 引用
            import transformers.tokenization_utils_base as tub
            
            # 保存原始的 _from_pretrained 方法
            original_from_pretrained = tub.PreTrainedTokenizerBase._from_pretrained.__func__
            
            # 创建一个包装函数，在调用前临时修改 model_info
            @classmethod
            def patched_from_pretrained(cls, *args, **kwargs):
                # 临时替换 model_info
                import huggingface_hub
                orig_model_info = huggingface_hub.model_info
                huggingface_hub.model_info = lambda *a, **kw: type('obj', (object,), {'tags': []})()
                
                # 同时 patch tub 模块内的引用
                if hasattr(tub, 'model_info'):
                    tub.model_info = huggingface_hub.model_info
                
                try:
                    return original_from_pretrained(cls, *args, **kwargs)
                finally:
                    huggingface_hub.model_info = orig_model_info
            
            tub.PreTrainedTokenizerBase._from_pretrained = patched_from_pretrained
            
            from transformers import Qwen2VLForConditionalGeneration, AutoProcessor
            
            logger.info(f"开始加载 Qwen2-VL 模型: {self.model_name}")
            
            if self.device == "cuda" and not torch.cuda.is_available():
                logger.warning("CUDA 不可用，切换到 CPU")
                self.device = "cpu"
            
            logger.info(f"使用设备: {self.device}")
            
            self._processor = AutoProcessor.from_pretrained(
                self.model_name,
                local_files_only=True,
                trust_remote_code=True,
            )
            logger.info("Processor 加载完成")
            
            dtype = torch.float16 if self.device == "cuda" else torch.float32
            self._model = Qwen2VLForConditionalGeneration.from_pretrained(
                self.model_name,
                torch_dtype=dtype,
                device_map=self.device if self.device == "cuda" else None,
                local_files_only=True,
                trust_remote_code=True,
            ).eval()
            
            if self.device == "cpu":
                self._model = self._model.to(self.device)
            
            self._loaded = True
            logger.info("Qwen2-VL 模型加载成功")
            
        except Exception as e:
            logger.error(f"Qwen2-VL 模型加载失败: {str(e)}", exc_info=True)
            raise BehaviorAnalyzerError(
                ErrorCodes.VLM_LOAD_ERROR,
                f"无法加载 Qwen2-VL 模型: {self.model_name}, 错误: {str(e)}"
            )
    
    def inference(self, pil_image: Image.Image, prompt: str) -> str:
        import torch
        import time
        from qwen_vl_utils import process_vision_info
        
        t0 = time.perf_counter()
        
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "image", "image": pil_image},
                    {"type": "text", "text": prompt}
                ]
            }
        ]
        
        text = self._processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        image_inputs, video_inputs = process_vision_info(messages)
        t_preprocess = time.perf_counter() - t0
        
        t0 = time.perf_counter()
        inputs = self._processor(
            text=[text],
            images=image_inputs,
            videos=video_inputs,
            padding=True,
            return_tensors="pt"
        ).to(self._model.device)
        t_tokenize = time.perf_counter() - t0
        
        t0 = time.perf_counter()
        with torch.no_grad():
            # 低温度时使用贪婪解码，更快更稳定
            if self.temperature < 0.3:
                generated_ids = self._model.generate(
                    **inputs,
                    max_new_tokens=self.max_new_tokens,
                    do_sample=False
                )
            else:
                generated_ids = self._model.generate(
                    **inputs,
                    max_new_tokens=self.max_new_tokens,
                    temperature=self.temperature,
                    do_sample=True
                )
        t_generate = time.perf_counter() - t0
        
        generated_ids_trimmed = [
            out_ids[len(in_ids):] 
            for in_ids, out_ids in zip(inputs.input_ids, generated_ids)
        ]
        
        response = self._processor.batch_decode(
            generated_ids_trimmed,
            skip_special_tokens=True,
            clean_up_tokenization_spaces=False
        )[0]
        
        logger.debug(
            f"VLM 推理详情: 预处理={t_preprocess*1000:.1f}ms, "
            f"tokenize={t_tokenize*1000:.1f}ms, "
            f"生成={t_generate*1000:.1f}ms"
        )
        
        return response


class MiniCPMVBackend(BaseVLMBackend):
    """MiniCPM-V 后端"""
    
    def load_model(self) -> None:
        if self._loaded:
            return
        
        try:
            from transformers import AutoModel, AutoTokenizer
            import torch
            
            if self.device == "cuda" and not torch.cuda.is_available():
                self.device = "cpu"
            
            self._processor = AutoTokenizer.from_pretrained(
                self.model_name,
                local_files_only=True,
                trust_remote_code=True
            )
            
            dtype = torch.float16 if self.device == "cuda" else torch.float32
            self._model = AutoModel.from_pretrained(
                self.model_name,
                torch_dtype=dtype,
                local_files_only=True,
                trust_remote_code=True
            ).eval()
            
            if self.device == "cuda":
                self._model = self._model.cuda()
            
            self._loaded = True
            
        except Exception as e:
            raise BehaviorAnalyzerError(
                ErrorCodes.VLM_LOAD_ERROR,
                f"无法加载 MiniCPM-V 模型: {self.model_name}, 错误: {str(e)}"
            )
    
    def inference(self, pil_image: Image.Image, prompt: str) -> str:
        msgs = [{"role": "user", "content": [pil_image, prompt]}]
        
        response = self._model.chat(
            image=None,
            msgs=msgs,
            tokenizer=self._processor,
            max_new_tokens=self.max_new_tokens,
            temperature=self.temperature,
            sampling=True
        )
        
        return response


class Qwen3VLBackend(BaseVLMBackend):
    """Qwen3-VL 后端 - 更强的视觉理解能力，8GB 显存可运行"""
    
    def load_model(self) -> None:
        if self._loaded:
            return
        
        try:
            from transformers import AutoModelForVision2Seq, AutoProcessor
            import torch
            
            logger.info(f"开始加载 Qwen3-VL 模型: {self.model_name}")
            
            if self.device == "cuda" and not torch.cuda.is_available():
                logger.warning("CUDA 不可用，切换到 CPU")
                self.device = "cpu"
            
            logger.info(f"使用设备: {self.device}")
            
            # Qwen3-VL 使用 AutoModelForVision2Seq 加载
            self._processor = AutoProcessor.from_pretrained(
                self.model_name,
                local_files_only=True,
                trust_remote_code=True
            )
            logger.info("Processor 加载完成")
            
            dtype = torch.float16 if self.device == "cuda" else torch.float32
            self._model = AutoModelForVision2Seq.from_pretrained(
                self.model_name,
                torch_dtype=dtype,
                device_map="auto" if self.device == "cuda" else None,
                local_files_only=True,
                trust_remote_code=True
            ).eval()
            
            if self.device == "cpu":
                self._model = self._model.to(self.device)
            
            self._loaded = True
            logger.info("Qwen3-VL 模型加载成功")
            
        except Exception as e:
            logger.error(f"Qwen3-VL 模型加载失败: {str(e)}", exc_info=True)
            raise BehaviorAnalyzerError(
                ErrorCodes.VLM_LOAD_ERROR,
                f"无法加载 Qwen3-VL 模型: {self.model_name}, 错误: {str(e)}"
            )
    
    def inference(self, pil_image: Image.Image, prompt: str) -> str:
        import torch
        import time
        from qwen_vl_utils import process_vision_info
        
        t0 = time.perf_counter()
        
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "image", "image": pil_image},
                    {"type": "text", "text": prompt}
                ]
            }
        ]
        
        text = self._processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        image_inputs, video_inputs = process_vision_info(messages)
        t_preprocess = time.perf_counter() - t0
        
        t0 = time.perf_counter()
        inputs = self._processor(
            text=[text],
            images=image_inputs,
            videos=video_inputs,
            padding=True,
            return_tensors="pt"
        ).to(self._model.device)
        t_tokenize = time.perf_counter() - t0
        
        t0 = time.perf_counter()
        with torch.no_grad():
            # 低温度时使用贪婪解码，更快更稳定
            if self.temperature < 0.3:
                generated_ids = self._model.generate(
                    **inputs,
                    max_new_tokens=self.max_new_tokens,
                    do_sample=False
                )
            else:
                generated_ids = self._model.generate(
                    **inputs,
                    max_new_tokens=self.max_new_tokens,
                    temperature=self.temperature,
                    do_sample=True
                )
        t_generate = time.perf_counter() - t0
        
        generated_ids_trimmed = [
            out_ids[len(in_ids):] 
            for in_ids, out_ids in zip(inputs.input_ids, generated_ids)
        ]
        
        response = self._processor.batch_decode(
            generated_ids_trimmed,
            skip_special_tokens=True,
            clean_up_tokenization_spaces=False
        )[0]
        
        logger.debug(
            f"Qwen3-VL 推理详情: 预处理={t_preprocess*1000:.1f}ms, "
            f"tokenize={t_tokenize*1000:.1f}ms, "
            f"生成={t_generate*1000:.1f}ms"
        )
        
        return response


# 后端注册表
VLM_BACKENDS = {
    "qwen2-vl": Qwen2VLBackend,
    "qwen3-vl": Qwen3VLBackend,
    "minicpm-v": MiniCPMVBackend
}


class BehaviorAnalyzer:
    """
    行为分析器，支持多种 VLM 后端。
    
    Usage:
        analyzer = BehaviorAnalyzer(model_type="qwen2-vl")
        result = analyzer.analyze(person_image)
        description = analyzer.generate_description(person_id, result.behavior_type)
    """
    
    def __init__(
        self,
        model_type: str = "qwen2-vl",
        model_name: str = None,
        device: str = "cuda",
        max_new_tokens: int = 256,
        temperature: float = 0.7
    ):
        """
        初始化行为分析器。
        
        Args:
            model_type: 模型类型 (qwen2-vl, qwen3-vl, minicpm-v)
            model_name: 模型名称，为 None 时使用默认值
            device: 运行设备
            max_new_tokens: 最大生成 token 数
            temperature: 生成温度
        """
        if model_type not in VLM_BACKENDS:
            raise ValueError(f"不支持的模型类型: {model_type}, 可选: {list(VLM_BACKENDS.keys())}")
        
        # 默认模型名称
        default_models = {
            "qwen2-vl": "Qwen/Qwen2-VL-2B-Instruct",
            "qwen3-vl": "Qwen/Qwen3-VL-4B-Instruct",
            "minicpm-v": "openbmb/MiniCPM-V-2_6"
        }
        
        if model_name is None:
            model_name = default_models[model_type]
        
        self.model_type = model_type
        self._backend: BaseVLMBackend = VLM_BACKENDS[model_type](
            model_name=model_name,
            device=device,
            max_new_tokens=max_new_tokens,
            temperature=temperature
        )
    
    def analyze(self, person_image: np.ndarray) -> BehaviorResult:
        """
        分析人员行为。
        
        Args:
            person_image: 人员区域图像 (BGR 格式)
            
        Returns:
            BehaviorResult 对象
        """
        if person_image is None or person_image.size == 0:
            logger.warning("输入图像无效")
            return BehaviorResult(
                behavior_type="unknown",
                confidence=0.0,
                description_cn="图像无效"
            )
        
        try:
            # 延迟加载模型
            if not self._backend.is_loaded():
                logger.info(f"正在加载 VLM 模型: {self._backend.model_name}")
            self._backend.load_model()
            
            # BGR -> RGB -> PIL
            import cv2
            rgb_image = cv2.cvtColor(person_image, cv2.COLOR_BGR2RGB)
            pil_image = Image.fromarray(rgb_image)
            
            # 限制图片尺寸以加速推理
            w, h = pil_image.size
            if max(w, h) > VLM_MAX_IMAGE_SIZE:
                scale = VLM_MAX_IMAGE_SIZE / max(w, h)
                new_size = (int(w * scale), int(h * scale))
                pil_image = pil_image.resize(new_size, Image.LANCZOS)
                logger.debug(f"图片缩放: {w}x{h} -> {new_size[0]}x{new_size[1]}")
            
            # 执行推理
            logger.debug("开始 VLM 推理...")
            response = self._backend.inference(pil_image, BEHAVIOR_PROMPT)
            logger.debug(f"VLM 响应: {response}")
            
            # 解析行为类型
            behavior_type = self._backend.parse_behavior(response)
            logger.info(f"识别到行为: {behavior_type}")
            
            return BehaviorResult(
                behavior_type=behavior_type,
                confidence=0.8 if behavior_type != "unknown" else 0.3,
                description_cn=BEHAVIOR_TYPES.get(behavior_type, "未知")
            )
            
        except BehaviorAnalyzerError as e:
            logger.error(f"行为分析错误: {e.message}")
            raise
        except Exception as e:
            logger.error(f"VLM 分析失败: {str(e)}", exc_info=True)
            return BehaviorResult(
                behavior_type="unknown",
                confidence=0.0,
                description_cn=f"分析失败: {str(e)}"
            )
    
    def generate_description(self, person_id: int, behavior_type: str) -> str:
        """生成中文描述"""
        template = BEHAVIOR_DESCRIPTIONS.get(
            behavior_type,
            BEHAVIOR_DESCRIPTIONS["unknown"]
        )
        return template.format(person_id=person_id)
    
    def is_loaded(self) -> bool:
        """检查模型是否已加载"""
        return self._backend.is_loaded()
