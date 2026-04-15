from celery import shared_task
from celery.utils.log import get_task_logger
from celery.exceptions import SoftTimeLimitExceeded, TimeLimitExceeded
from typing import Dict, Any
import aiohttp
import asyncio
import threading
import time
from functools import wraps
from celery_app import celery_app, update_task_status
from inference_service import inference_service
from models import ModelType
from config import settings

logger = get_task_logger(__name__)

class TaskTimeoutError(Exception):
    pass

def timeout_decorator(seconds: int):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            result = [None]
            exception = [None]
            
            def target():
                try:
                    result[0] = func(*args, **kwargs)
                except Exception as e:
                    exception[0] = e
            
            thread = threading.Thread(target=target)
            thread.daemon = True
            thread.start()
            thread.join(timeout=seconds)
            
            if thread.is_alive():
                raise TaskTimeoutError(f"任务执行超时（限制: {seconds}秒）")
            
            if exception[0] is not None:
                raise exception[0]
            
            return result[0]
        return wrapper
    return decorator

@shared_task(
    bind=True,
    max_retries=settings.MAX_RETRIES,
    time_limit=settings.TASK_TIMEOUT,
    soft_time_limit=settings.TASK_TIMEOUT - 30,
    acks_late=True,
    reject_on_worker_lost=True
)
def execute_inference_task(
    self,
    model_type: str,
    input_data: Dict[str, Any],
    parameters: Dict[str, Any],
    callback_url: str = None
) -> Dict[str, Any]:
    task_id = self.request.id
    logger.info(f"开始执行推理任务: {task_id}, 模型类型: {model_type}")
    
    try:
        model_type_enum = ModelType(model_type)
        
        @timeout_decorator(settings.TASK_TIMEOUT - 5)
        def run_inference():
            return inference_service.infer(
                model_type_enum,
                input_data,
                parameters
            )
        
        result = run_inference()
        
        if callback_url:
            try:
                asyncio.run(send_callback(callback_url, task_id, result, None))
            except Exception as e:
                logger.warning(f"发送回调失败: {str(e)}")
        
        logger.info(f"推理任务完成: {task_id}")
        return result
        
    except SoftTimeLimitExceeded:
        error_msg = f"任务执行超时（软限制: {settings.TASK_TIMEOUT - 30}秒）"
        logger.error(f"{error_msg}: {task_id}")
        
        update_task_status(
            task_id,
            settings.TASK_STATUS_FAILED,
            error=error_msg,
            completed_at=time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())
        )
        
        if callback_url:
            try:
                asyncio.run(send_callback(callback_url, task_id, None, error_msg))
            except Exception as e:
                logger.warning(f"发送错误回调失败: {str(e)}")
        
        raise SoftTimeLimitExceeded(error_msg)
        
    except TimeLimitExceeded:
        error_msg = f"任务执行超时（硬限制: {settings.TASK_TIMEOUT}秒）"
        logger.error(f"{error_msg}: {task_id}")
        
        update_task_status(
            task_id,
            settings.TASK_STATUS_FAILED,
            error=error_msg,
            completed_at=time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())
        )
        
        if callback_url:
            try:
                asyncio.run(send_callback(callback_url, task_id, None, error_msg))
            except Exception as e:
                logger.warning(f"发送错误回调失败: {str(e)}")
        
        raise TimeLimitExceeded(error_msg)
        
    except TaskTimeoutError as e:
        error_msg = str(e)
        logger.error(f"{error_msg}: {task_id}")
        
        update_task_status(
            task_id,
            settings.TASK_STATUS_FAILED,
            error=error_msg,
            completed_at=time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())
        )
        
        if callback_url:
            try:
                asyncio.run(send_callback(callback_url, task_id, None, error_msg))
            except Exception as callback_error:
                logger.warning(f"发送错误回调失败: {str(callback_error)}")
        
        if self.request.retries < settings.MAX_RETRIES:
            raise self.retry(exc=e, countdown=2 ** self.request.retries)
        
        raise
        
    except Exception as e:
        error_msg = str(e)
        logger.error(f"推理任务执行失败: {task_id}, 错误: {error_msg}")
        
        update_task_status(
            task_id,
            settings.TASK_STATUS_FAILED,
            error=error_msg,
            completed_at=time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())
        )
        
        if callback_url:
            try:
                asyncio.run(send_callback(callback_url, task_id, None, error_msg))
            except Exception as callback_error:
                logger.warning(f"发送错误回调失败: {str(callback_error)}")
        
        if self.request.retries < settings.MAX_RETRIES:
            logger.info(f"任务重试: {task_id}, 重试次数: {self.request.retries + 1}/{settings.MAX_RETRIES}")
            raise self.retry(exc=e, countdown=2 ** self.request.retries)
        
        raise

async def send_callback(
    callback_url: str,
    task_id: str,
    result: Dict[str, Any] = None,
    error: str = None
) -> None:
    callback_data = {
        "task_id": task_id,
        "status": "completed" if result else "failed",
        "result": result,
        "error": error
    }
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                callback_url,
                json=callback_data,
                timeout=aiohttp.ClientTimeout(total=10)
            ) as response:
                if response.status != 200:
                    logger.warning(f"回调请求返回非200状态码: {response.status}")
    except Exception as e:
        logger.error(f"发送回调请求失败: {str(e)}")
        raise

def submit_inference_task(
    model_type: ModelType,
    input_data: Dict[str, Any],
    parameters: Dict[str, Any],
    callback_url: str = None
) -> str:
    if not inference_service.validate_input(model_type, input_data):
        raise ValueError(f"输入数据验证失败")
    
    task = execute_inference_task.apply_async(
        kwargs={
            "model_type": model_type.value,
            "input_data": input_data,
            "parameters": parameters,
            "callback_url": callback_url
        },
        time_limit=settings.TASK_TIMEOUT,
        soft_time_limit=settings.TASK_TIMEOUT - 30
    )
    
    update_task_status(
        task.id,
        settings.TASK_STATUS_PENDING,
        model_type=model_type.value,
        input_data=input_data,
        parameters=parameters,
        timeout_seconds=settings.TASK_TIMEOUT
    )
    
    logger.info(f"任务已提交: {task.id}")
    return task.id
