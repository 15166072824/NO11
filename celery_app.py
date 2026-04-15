from celery import Celery
from celery.signals import (
    task_prerun, 
    task_postrun, 
    task_failure, 
    task_revoked,
    task_success,
    task_internal_error
)
from celery.exceptions import SoftTimeLimitExceeded, TimeLimitExceeded
from datetime import datetime
import json
import redis
import signal
import traceback
from typing import Dict, Any, Optional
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
    task_soft_time_limit=settings.TASK_SOFT_TIMEOUT,
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=100,
    task_acks_late=True,
    worker_cancel_long_running_tasks_on_connection_loss=True,
    task_ignore_result=False,
    task_store_errors_even_if_ignored=True,
)

redis_client = redis.from_url(settings.REDIS_URL)
TASK_INFO_PREFIX = "task_info:"
TASK_LOG_PREFIX = "task_log:"

STATE_TRANSITIONS = {
    None: ["pending"],
    "pending": ["processing", "cancelled"],
    "processing": ["completed", "failed", "timeout", "cancelled"],
    "completed": [],
    "failed": [],
    "timeout": [],
    "cancelled": [],
}

def get_task_info_key(task_id: str) -> str:
    return f"{TASK_INFO_PREFIX}{task_id}"

def get_task_log_key(task_id: str) -> str:
    return f"{TASK_LOG_PREFIX}{task_id}"

def can_transition_to(current_status: Optional[str], new_status: str) -> bool:
    if current_status is None:
        return new_status in STATE_TRANSITIONS[None]
    return new_status in STATE_TRANSITIONS.get(current_status, [])

def log_task_event(task_id: str, event: str, details: Dict[str, Any] = None):
    log_key = get_task_log_key(task_id)
    log_entry = {
        "timestamp": datetime.utcnow().isoformat(),
        "event": event,
        "details": details or {}
    }
    redis_client.rpush(log_key, json.dumps(log_entry, ensure_ascii=False))
    redis_client.expire(log_key, 86400)

def update_task_status(
    task_id: str, 
    status: str, 
    force: bool = False,
    **kwargs
) -> bool:
    key = get_task_info_key(task_id)
    
    existing = redis_client.get(key)
    if existing:
        task_info = json.loads(existing)
        current_status = task_info.get("status")
        
        if not force and not can_transition_to(current_status, status):
            log_task_event(
                task_id, 
                "status_skip", 
                {
                    "reason": f"无效的状态转换: {current_status} -> {status}",
                    "attempted_status": status,
                    "current_status": current_status
                }
            )
            return False
    else:
        task_info = {
            "task_id": task_id,
            "created_at": datetime.utcnow().isoformat()
        }
    
    old_status = task_info.get("status")
    task_info["status"] = status
    task_info["updated_at"] = datetime.utcnow().isoformat()
    
    for key, value in kwargs.items():
        if value is not None:
            task_info[key] = value
    
    redis_client.setex(key, 86400, json.dumps(task_info, ensure_ascii=False))
    
    log_task_event(
        task_id,
        "status_change",
        {
            "old_status": old_status,
            "new_status": status,
            "updates": {k: v for k, v in kwargs.items() if v is not None}
        }
    )
    
    return True

def get_task_info(task_id: str) -> Optional[Dict[str, Any]]:
    key = get_task_info_key(task_id)
    result = redis_client.get(key)
    if result:
        return json.loads(result)
    return None

def get_task_logs(task_id: str) -> list:
    log_key = get_task_log_key(task_id)
    logs = redis_client.lrange(log_key, 0, -1)
    return [json.loads(log) for log in logs]

def is_timeout_exception(exception: Exception) -> bool:
    exception_str = str(exception)
    exception_type = type(exception).__name__
    
    timeout_indicators = [
        "TimeLimitExceeded",
        "SoftTimeLimitExceeded",
        "超时",
        "timeout",
        "TaskTimeoutError"
    ]
    
    for indicator in timeout_indicators:
        if indicator in exception_str or indicator in exception_type:
            return True
    
    return False

def get_timeout_error_message(exception: Exception = None, signum: int = None) -> str:
    if signum == signal.SIGKILL:
        return f"任务执行超时（硬限制: {settings.TASK_TIMEOUT}秒）"
    elif signum == signal.SIGUSR1:
        return f"任务执行超时（软限制: {settings.TASK_SOFT_TIMEOUT}秒）"
    elif exception is not None:
        exception_str = str(exception)
        if "SoftTimeLimitExceeded" in exception_str:
            return f"任务执行超时（软限制: {settings.TASK_SOFT_TIMEOUT}秒）"
        elif "TimeLimitExceeded" in exception_str:
            return f"任务执行超时（硬限制: {settings.TASK_TIMEOUT}秒）"
        return exception_str
    return "任务执行超时"

@task_prerun.connect
def task_prerun_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, **extra_kwargs):
    log_task_event(
        task_id,
        "task_start",
        {
            "task_name": task.name if task else None,
            "args": str(args)[:200] if args else None,
            "kwargs_keys": list(kwargs.keys()) if kwargs else None
        }
    )
    
    update_task_status(
        task_id,
        settings.TASK_STATUS_PROCESSING,
        started_at=datetime.utcnow().isoformat()
    )

@task_success.connect
def task_success_handler(sender=None, result=None, **extra_kwargs):
    task_id = sender.request.id if sender and hasattr(sender, 'request') else None
    if not task_id:
        return
    
    log_task_event(
        task_id,
        "task_success",
        {"result_type": type(result).__name__}
    )
    
    update_task_status(
        task_id,
        settings.TASK_STATUS_COMPLETED,
        result=result,
        completed_at=datetime.utcnow().isoformat()
    )

@task_failure.connect
def task_failure_handler(
    sender=None, 
    task_id=None, 
    exception=None, 
    args=None, 
    kwargs=None, 
    traceback_obj=None, 
    einfo=None, 
    **extra_kwargs
):
    if not task_id:
        return
    
    exception_type = type(exception).__name__ if exception else "Unknown"
    exception_str = str(exception) if exception else "未知错误"
    
    log_task_event(
        task_id,
        "task_failure",
        {
            "exception_type": exception_type,
            "exception_message": exception_str[:500],
            "traceback": str(traceback_obj)[:1000] if traceback_obj else None
        }
    )
    
    if is_timeout_exception(exception):
        error_msg = get_timeout_error_message(exception=exception)
        update_task_status(
            task_id,
            settings.TASK_STATUS_TIMEOUT,
            error=error_msg,
            exception_type=exception_type,
            traceback=str(traceback_obj) if traceback_obj else None,
            completed_at=datetime.utcnow().isoformat()
        )
    else:
        update_task_status(
            task_id,
            settings.TASK_STATUS_FAILED,
            error=exception_str,
            exception_type=exception_type,
            traceback=str(traceback_obj) if traceback_obj else None,
            completed_at=datetime.utcnow().isoformat()
        )

@task_revoked.connect
def task_revoked_handler(
    sender=None, 
    request=None, 
    terminated=None, 
    signum=None, 
    expired=None, 
    **extra_kwargs
):
    task_id = request.id if request else None
    if not task_id:
        return
    
    log_task_event(
        task_id,
        "task_revoked",
        {
            "terminated": terminated,
            "signum": signum,
            "expired": expired,
            "signal_name": signal.Signals(signum).name if signum else None
        }
    )
    
    is_timeout = (
        signum == signal.SIGKILL or 
        signum == signal.SIGUSR1 or
        expired
    )
    
    if is_timeout:
        error_msg = get_timeout_error_message(signum=signum)
        update_task_status(
            task_id,
            settings.TASK_STATUS_TIMEOUT,
            error=error_msg,
            signum=signum,
            expired=expired,
            completed_at=datetime.utcnow().isoformat()
        )
    else:
        update_task_status(
            task_id,
            settings.TASK_STATUS_CANCELLED,
            error="任务被手动撤销",
            signum=signum,
            terminated=terminated,
            completed_at=datetime.utcnow().isoformat()
        )

@task_internal_error.connect
def task_internal_error_handler(
    sender=None,
    task_id=None,
    exception=None,
    args=None,
    kwargs=None,
    **extra_kwargs
):
    if not task_id:
        return
    
    log_task_event(
        task_id,
        "internal_error",
        {
            "exception_type": type(exception).__name__ if exception else None,
            "exception_message": str(exception)[:500] if exception else None
        }
    )
    
    update_task_status(
        task_id,
        settings.TASK_STATUS_FAILED,
        error=f"内部错误: {str(exception)[:200]}" if exception else "未知内部错误",
        completed_at=datetime.utcnow().isoformat()
    )

@task_postrun.connect
def task_postrun_handler(
    sender=None, 
    task_id=None, 
    task=None, 
    args=None, 
    kwargs=None, 
    retval=None, 
    state=None, 
    **extra_kwargs
):
    if not task_id:
        return
    
    log_task_event(
        task_id,
        "task_postrun",
        {
            "state": state,
            "retval_type": type(retval).__name__ if retval else None
        }
    )
    
    task_info = get_task_info(task_id)
    if task_info:
        current_status = task_info.get("status")
        
        if current_status in [settings.TASK_STATUS_PROCESSING, settings.TASK_STATUS_PENDING]:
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
                    error=str(retval) if retval else "任务执行失败",
                    completed_at=datetime.utcnow().isoformat()
                )
            elif state == "REVOKED":
                update_task_status(
                    task_id,
                    settings.TASK_STATUS_CANCELLED,
                    error="任务被撤销",
                    completed_at=datetime.utcnow().isoformat()
                )
