import os
from typing import List

class Settings:
    APP_NAME: str = "模型推理API服务"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"
    
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", 8000))
    
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    
    CELERY_BROKER_URL: str = REDIS_URL
    CELERY_RESULT_BACKEND: str = REDIS_URL
    
    MAX_RETRIES: int = 3
    TASK_TIMEOUT: int = int(os.getenv("TASK_TIMEOUT", 300))
    TASK_SOFT_TIMEOUT: int = int(os.getenv("TASK_SOFT_TIMEOUT", TASK_TIMEOUT - 30))
    
    IDEMPOTENCY_KEY_HEADER: str = "X-Idempotency-Key"
    IDEMPOTENCY_KEY_EXPIRE: int = 86400
    
    SUPPORTED_MODELS: List[str] = ["text-generation", "image-classification", "object-detection"]
    
    TASK_STATUS_PENDING: str = "pending"
    TASK_STATUS_PROCESSING: str = "processing"
    TASK_STATUS_COMPLETED: str = "completed"
    TASK_STATUS_FAILED: str = "failed"
    TASK_STATUS_CANCELLED: str = "cancelled"
    TASK_STATUS_TIMEOUT: str = "timeout"

settings = Settings()
