import os
from typing import List

class Settings:
    # 应用基本设置
    APP_NAME: str = "模型推理API服务"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"
    
    # 服务器设置
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", 8000))
    
    # Redis设置（用于Celery和幂等校验）
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    
    # Celery设置
    CELERY_BROKER_URL: str = REDIS_URL
    CELERY_RESULT_BACKEND: str = REDIS_URL
    
    # 任务设置
    MAX_RETRIES: int = 3
    TASK_TIMEOUT: int = 300  # 5分钟超时
    
    # 幂等校验设置
    IDEMPOTENCY_KEY_HEADER: str = "X-Idempotency-Key"
    IDEMPOTENCY_KEY_EXPIRE: int = 86400  # 24小时过期
    
    # 支持的模型类型
    SUPPORTED_MODELS: List[str] = ["text-generation", "image-classification", "object-detection"]
    
    # 任务状态
    TASK_STATUS_PENDING: str = "pending"
    TASK_STATUS_PROCESSING: str = "processing"
    TASK_STATUS_COMPLETED: str = "completed"
    TASK_STATUS_FAILED: str = "failed"
    TASK_STATUS_CANCELLED: str = "cancelled"

settings = Settings()
