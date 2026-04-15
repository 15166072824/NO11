from typing import Dict, Any, Optional
import time
import random
import threading
from abc import ABC, abstractmethod
from models import ModelType

class InferenceTimeoutError(Exception):
    pass

def interruptible_sleep(seconds: float, stop_event: threading.Event = None):
    if stop_event is None:
        time.sleep(seconds)
        return
    
    stop_event.wait(timeout=seconds)
    if stop_event.is_set():
        raise InferenceTimeoutError("推理操作被中断")

class BaseInferenceEngine(ABC):
    
    @abstractmethod
    def infer(self, input_data: Dict[str, Any], parameters: Dict[str, Any], stop_event: threading.Event = None) -> Dict[str, Any]:
        pass
    
    @abstractmethod
    def validate_input(self, input_data: Dict[str, Any]) -> bool:
        pass

class TextGenerationEngine(BaseInferenceEngine):
    
    def validate_input(self, input_data: Dict[str, Any]) -> bool:
        if "prompt" not in input_data:
            return False
        if not isinstance(input_data["prompt"], str):
            return False
        return True
    
    def infer(self, input_data: Dict[str, Any], parameters: Dict[str, Any], stop_event: threading.Event = None) -> Dict[str, Any]:
        prompt = input_data["prompt"]
        max_tokens = parameters.get("max_tokens", 100)
        temperature = parameters.get("temperature", 0.7)
        
        simulate_delay = parameters.get("_simulate_delay", None)
        if simulate_delay is not None:
            interruptible_sleep(simulate_delay, stop_event)
        else:
            interruptible_sleep(random.uniform(1, 3), stop_event)
        
        generated_text = f"基于提示 '{prompt}' 生成的文本内容。"
        generated_text += " 这是一个模拟的文本生成结果，实际应用中会调用真实的模型。"
        
        return {
            "model_type": "text-generation",
            "input": prompt,
            "output": generated_text,
            "parameters": {
                "max_tokens": max_tokens,
                "temperature": temperature
            },
            "metadata": {
                "tokens_generated": len(generated_text.split()),
                "processing_time": random.uniform(0.5, 2.0)
            }
        }

class ImageClassificationEngine(BaseInferenceEngine):
    
    def validate_input(self, input_data: Dict[str, Any]) -> bool:
        if "image" not in input_data and "image_url" not in input_data:
            return False
        return True
    
    def infer(self, input_data: Dict[str, Any], parameters: Dict[str, Any], stop_event: threading.Event = None) -> Dict[str, Any]:
        image_source = input_data.get("image") or input_data.get("image_url")
        top_k = parameters.get("top_k", 5)
        
        simulate_delay = parameters.get("_simulate_delay", None)
        if simulate_delay is not None:
            interruptible_sleep(simulate_delay, stop_event)
        else:
            interruptible_sleep(random.uniform(2, 4), stop_event)
        
        categories = [
            "猫", "狗", "汽车", "树", "建筑",
            "人", "食物", "电子设备", "家具", "自然景观"
        ]
        
        predictions = []
        for i in range(min(top_k, len(categories))):
            category = random.choice(categories)
            confidence = random.uniform(0.5, 0.99)
            predictions.append({
                "category": category,
                "confidence": round(confidence, 4),
                "rank": i + 1
            })
        
        predictions.sort(key=lambda x: x["confidence"], reverse=True)
        
        return {
            "model_type": "image-classification",
            "input": str(image_source)[:100] + "..." if len(str(image_source)) > 100 else str(image_source),
            "predictions": predictions,
            "top_k": top_k,
            "metadata": {
                "processing_time": random.uniform(1.0, 3.0),
                "image_size": parameters.get("image_size", "224x224")
            }
        }

class ObjectDetectionEngine(BaseInferenceEngine):
    
    def validate_input(self, input_data: Dict[str, Any]) -> bool:
        if "image" not in input_data and "image_url" not in input_data:
            return False
        return True
    
    def infer(self, input_data: Dict[str, Any], parameters: Dict[str, Any], stop_event: threading.Event = None) -> Dict[str, Any]:
        image_source = input_data.get("image") or input_data.get("image_url")
        confidence_threshold = parameters.get("confidence_threshold", 0.5)
        
        simulate_delay = parameters.get("_simulate_delay", None)
        if simulate_delay is not None:
            interruptible_sleep(simulate_delay, stop_event)
        else:
            interruptible_sleep(random.uniform(3, 6), stop_event)
        
        object_classes = [
            "人", "汽车", "自行车", "狗", "猫",
            "椅子", "桌子", "电视", "手机", "书"
        ]
        
        detections = []
        num_objects = random.randint(1, 5)
        
        for i in range(num_objects):
            obj_class = random.choice(object_classes)
            confidence = random.uniform(confidence_threshold, 0.99)
            
            x1 = random.randint(0, 400)
            y1 = random.randint(0, 300)
            x2 = x1 + random.randint(50, 200)
            y2 = y1 + random.randint(50, 200)
            
            detections.append({
                "class": obj_class,
                "confidence": round(confidence, 4),
                "bounding_box": {
                    "x1": x1,
                    "y1": y1,
                    "x2": x2,
                    "y2": y2
                }
            })
        
        detections.sort(key=lambda x: x["confidence"], reverse=True)
        
        return {
            "model_type": "object-detection",
            "input": str(image_source)[:100] + "..." if len(str(image_source)) > 100 else str(image_source),
            "detections": detections,
            "num_detections": len(detections),
            "confidence_threshold": confidence_threshold,
            "metadata": {
                "processing_time": random.uniform(2.0, 5.0),
                "image_resolution": parameters.get("image_resolution", "640x480")
            }
        }

class InferenceService:
    
    def __init__(self):
        self.engines = {
            ModelType.TEXT_GENERATION: TextGenerationEngine(),
            ModelType.IMAGE_CLASSIFICATION: ImageClassificationEngine(),
            ModelType.OBJECT_DETECTION: ObjectDetectionEngine()
        }
    
    def get_engine(self, model_type: ModelType) -> BaseInferenceEngine:
        if model_type not in self.engines:
            raise ValueError(f"不支持的模型类型: {model_type}")
        return self.engines[model_type]
    
    def validate_input(self, model_type: ModelType, input_data: Dict[str, Any]) -> bool:
        engine = self.get_engine(model_type)
        return engine.validate_input(input_data)
    
    def infer(self, model_type: ModelType, input_data: Dict[str, Any], parameters: Dict[str, Any], stop_event: threading.Event = None) -> Dict[str, Any]:
        engine = self.get_engine(model_type)
        
        if not engine.validate_input(input_data):
            raise ValueError(f"输入数据验证失败: {input_data}")
        
        return engine.infer(input_data, parameters, stop_event)

inference_service = InferenceService()
