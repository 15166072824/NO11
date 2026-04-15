from celery import Celery
from celery.signals import task_prerun, task_postrun, task_failure, task_revoked
from datetime import datetime
import json
import redis
import signal
from config import settings

celery_app = Celery(
    "model_inference",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND
)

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
    task_acks_late=True,
    worker_cancel_long_running_tasks_on_connection_loss=True,
)

redis_client = redis.from_url(settings.REDIS_URL)
TASK_INFO_PREFIX = "task_info:"

def get_task_info_key(task_id: str) -> str:
    return f"{TASK_INFO_PREFIX}{task_id}"

def update_task_status(task_id: str, status: str, **kwargs):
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
    
    redis_client.setex(key, 86400, json.dumps(task_info))

def get_task_info(task_id: str):
    key = get_task_info_key(task_id)
    result = redis_client.get(key)
    if result:
        return json.loads(result)
    return None

@task_prerun.connect
def task_prerun_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, **extra_kwargs):
    update_task_status(
        task_id,
        settings.TASK_STATUS_PROCESSING,
        started_at=datetime.utcnow().isoformat()
    )

@task_postrun.connect
def task_postrun_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, retval=None, state=None, **extra_kwargs):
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
    elif state == "REVOKED":
        update_task_status(
            task_id,
            settings.TASK_STATUS_CANCELLED,
            error="任务被撤销（可能超时）",
            completed_at=datetime.utcnow().isoformat()
        )

@task_failure.connect
def task_failure_handler(sender=None, task_id=None, exception=None, args=None, kwargs=None, traceback=None, einfo=None, **extra_kwargs):
    error_msg = str(exception)
    if "TimeLimitExceeded" in error_msg or "SoftTimeLimitExceeded" in error_msg:
        error_msg = f"任务执行超时（限制: {settings.TASK_TIMEOUT}秒）"
    
    update_task_status(
        task_id,
        settings.TASK_STATUS_FAILED,
        error=error_msg,
        traceback=str(traceback) if traceback else None,
        completed_at=datetime.utcnow().isoformat()
    )

@task_revoked.connect
def task_revoked_handler(sender=None, request=None, terminated=None, signum=None, expired=None, **extra_kwargs):
    task_id = request.id if request else None
    if not task_id:
        return
    
    reason = "任务被撤销"
    if signum == signal.SIGKILL:
        reason = f"任务执行超时（硬限制: {settings.TASK_TIMEOUT}秒）"
    elif signum == signal.SIGUSR1:
        reason = f"任务执行超时（软限制: {settings.TASK_TIMEOUT - 30}秒）"
    elif expired:
        reason = "任务已过期"
    elif terminated:
        reason = "任务被终止"
    
    update_task_status(
        task_id,
        settings.TASK_STATUS_CANCELLED,
        error=reason,
        completed_at=datetime.utcnow().isoformat()
    )
