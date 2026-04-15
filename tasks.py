from celery import shared_task
from celery.utils.log import get_task_logger
from celery.exceptions import SoftTimeLimitExceeded, TimeLimitExceeded, Retry
from typing import Dict, Any, Optional
import aiohttp
import asyncio
from celery_app import (
    celery_app, 
    update_task_status, 
    log_task_event,
    is_timeout_exception
)
from inference_service import inference_service
from models import ModelType
from config import settings

logger = get_task_logger(__name__)

class NonRetryableError(Exception):
    pass

@shared_task(
    bind=True,
    max_retries=settings.MAX_RETRIES,
    time_limit=settings.TASK_TIMEOUT,
    soft_time_limit=settings.TASK_SOFT_TIMEOUT,
    acks_late=True,
    reject_on_worker_lost=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=60,
    retry_jitter=True,
)
def execute_inference_task(
    self,
    model_type: str,
    input_data: Dict[str, Any],
    parameters: Dict[str, Any],
    callback_url: str = None
) -> Dict[str, Any]:
    task_id = self.request.id
    retry_count = self.request.retries
    
    log_task_event(
        task_id,
        "task_execute_start",
        {
            "model_type": model_type,
            "retry_count": retry_count,
            "max_retries": settings.MAX_RETRIES,
            "timeout_seconds": settings.TASK_TIMEOUT
        }
    )
    
    logger.info(f"[任务 {task_id}] 开始执行，模型类型: {model_type}, 重试次数: {retry_count}")
    
    try:
        model_type_enum = ModelType(model_type)
        
        logger.info(f"[任务 {task_id}] 开始推理...")
        result = inference_service.infer(
            model_type_enum,
            input_data,
            parameters
        )
        
        logger.info(f"[任务 {task_id}] 推理完成")
        
        if callback_url:
            try:
                asyncio.run(send_callback(callback_url, task_id, result, None))
                logger.info(f"[任务 {task_id}] 回调通知发送成功")
            except Exception as e:
                logger.warning(f"[任务 {task_id}] 回调通知发送失败: {str(e)}")
                log_task_event(
                    task_id,
                    "callback_failed",
                    {"error": str(e)[:200]}
                )
        
        log_task_event(
            task_id,
            "task_execute_success",
            {"result_type": type(result).__name__}
        )
        
        return result
        
    except SoftTimeLimitExceeded as e:
        error_msg = f"任务执行超时（软限制: {settings.TASK_SOFT_TIMEOUT}秒）"
        logger.error(f"[任务 {task_id}] {error_msg}")
        
        log_task_event(
            task_id,
            "soft_timeout",
            {
                "soft_limit": settings.TASK_SOFT_TIMEOUT,
                "hard_limit": settings.TASK_TIMEOUT
            }
        )
        
        if callback_url:
            try:
                asyncio.run(send_callback(callback_url, task_id, None, error_msg))
            except Exception as callback_error:
                logger.warning(f"[任务 {task_id}] 错误回调发送失败: {str(callback_error)}")
        
        raise NonRetryableError(error_msg) from e
        
    except TimeLimitExceeded as e:
        error_msg = f"任务执行超时（硬限制: {settings.TASK_TIMEOUT}秒）"
        logger.error(f"[任务 {task_id}] {error_msg}")
        
        log_task_event(
            task_id,
            "hard_timeout",
            {"hard_limit": settings.TASK_TIMEOUT}
        )
        
        if callback_url:
            try:
                asyncio.run(send_callback(callback_url, task_id, None, error_msg))
            except Exception as callback_error:
                logger.warning(f"[任务 {task_id}] 错误回调发送失败: {str(callback_error)}")
        
        raise NonRetryableError(error_msg) from e
        
    except NonRetryableError:
        raise
        
    except Exception as e:
        error_msg = str(e)
        exception_type = type(e).__name__
        
        logger.error(f"[任务 {task_id}] 执行异常: {exception_type} - {error_msg}")
        
        log_task_event(
            task_id,
            "task_exception",
            {
                "exception_type": exception_type,
                "error_message": error_msg[:500],
                "retry_count": retry_count
            }
        )
        
        if is_timeout_exception(e):
            logger.warning(f"[任务 {task_id}] 检测到时类异常，不进行重试")
            raise NonRetryableError(f"任务执行超时: {error_msg}") from e
        
        if retry_count < settings.MAX_RETRIES:
            retry_delay = 2 ** retry_count
            logger.info(f"[任务 {task_id}] 准备重试，延迟 {retry_delay} 秒 (第 {retry_count + 1}/{settings.MAX_RETRIES} 次)")
            
            log_task_event(
                task_id,
                "task_retry",
                {
                    "retry_count": retry_count + 1,
                    "delay_seconds": retry_delay
                }
            )
            
            raise self.retry(exc=e, countdown=retry_delay)
        
        logger.error(f"[任务 {task_id}] 已达到最大重试次数 ({settings.MAX_RETRIES})，任务失败")
        
        if callback_url:
            try:
                asyncio.run(send_callback(callback_url, task_id, None, error_msg))
            except Exception as callback_error:
                logger.warning(f"[任务 {task_id}] 错误回调发送失败: {str(callback_error)}")
        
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
                    logger.warning(f"[任务 {task_id}] 回调请求返回非200状态码: {response.status}")
    except asyncio.TimeoutError:
        logger.error(f"[任务 {task_id}] 回调请求超时")
        raise
    except aiohttp.ClientError as e:
        logger.error(f"[任务 {task_id}] 回调请求网络错误: {str(e)}")
        raise
    except Exception as e:
        logger.error(f"[任务 {task_id}] 回调请求失败: {str(e)}")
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
        soft_time_limit=settings.TASK_SOFT_TIMEOUT
    )
    
    update_task_status(
        task.id,
        settings.TASK_STATUS_PENDING,
        model_type=model_type.value,
        input_data=input_data,
        parameters=parameters,
        timeout_seconds=settings.TASK_TIMEOUT,
        callback_url=callback_url
    )
    
    log_task_event(
        task.id,
        "task_submitted",
        {
            "model_type": model_type.value,
            "timeout_seconds": settings.TASK_TIMEOUT
        }
    )
    
    logger.info(f"任务已提交: {task.id}")
    return task.id
