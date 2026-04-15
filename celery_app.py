from celery import Celery
from celery.signals import task_prerun, task_postrun, task_failure
from datetime import datetime
import json
import redis
from config import settings

# 创建Celery实例
celery_app = Celery(
    "model_inference",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND
)

# 配置Celery
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=settings.TASK_TIMEOUT,
    task_soft_time_limit=settings.TASK_TIMEOUT - 30,
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=100,
)

# Redis客户端用于存储任务详细信息
redis_client = redis.from_url(settings.REDIS_URL)
TASK_INFO_PREFIX = "task_info:"

def get_task_info_key(task_id: str) -> str:
    return f"{TASK_INFO_PREFIX}{task_id}"

def update_task_status(task_id: str, status: str, **kwargs):
    """更新任务状态和信息"""
    key = get_task_info_key(task_id)
    existing = redis_client.get(key)
    
    if existing:
        task_info = json.loads(existing)
    else:
        task_info = {
            "task_id": task_id,
            "created_at": datetime.utcnow().isoformat()
        }
    
    task_info["status"] = status
    task_info.update(kwargs)
    
    # 存储24小时
    redis_client.setex(key, 86400, json.dumps(task_info))

def get_task_info(task_id: str):
    """获取任务信息"""
    key = get_task_info_key(task_id)
    result = redis_client.get(key)
    if result:
        return json.loads(result)
    return None

@task_prerun.connect
def task_prerun_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, **extra_kwargs):
    """任务开始前的处理"""
    update_task_status(
        task_id,
        settings.TASK_STATUS_PROCESSING,
        started_at=datetime.utcnow().isoformat()
    )

@task_postrun.connect
def task_postrun_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, retval=None, state=None, **extra_kwargs):
    """任务完成后的处理"""
    if state == "SUCCESS":
        update_task_status(
            task_id,
            settings.TASK_STATUS_COMPLETED,
            result=retval,
            completed_at=datetime.utcnow().isoformat()
        )
    elif state == "FAILURE":
        update_task_status(
            task_id,
            settings.TASK_STATUS_FAILED,
            error=str(retval) if retval else "未知错误",
            completed_at=datetime.utcnow().isoformat()
        )

@task_failure.connect
def task_failure_handler(sender=None, task_id=None, exception=None, args=None, kwargs=None, traceback=None, einfo=None, **extra_kwargs):
    """任务失败的处理"""
    update_task_status(
        task_id,
        settings.TASK_STATUS_FAILED,
        error=str(exception),
        traceback=str(traceback) if traceback else None,
        completed_at=datetime.utcnow().isoformat()
    )
