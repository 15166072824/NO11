from celery import shared_task
from celery.utils.log import get_task_logger
from typing import Dict, Any
import aiohttp
import asyncio
from celery_app import celery_app, update_task_status
from inference_service import inference_service
from models import ModelType
from config import settings

logger = get_task_logger(__name__)

@shared_task(bind=True, max_retries=settings.MAX_RETRIES)
def execute_inference_task(
    self,
    model_type: str,
    input_data: Dict[str, Any],
    parameters: Dict[str, Any],
    callback_url: str = None
) -> Dict[str, Any]:
    """
    执行模型推理任务
    
    Args:
        model_type: 模型类型
        input_data: 输入数据
        parameters: 推理参数
        callback_url: 回调URL
        
    Returns:
        推理结果
    """
    try:
        # 转换模型类型
        model_type_enum = ModelType(model_type)
        
        # 执行推理
        result = inference_service.infer(
            model_type_enum,
            input_data,
            parameters
        )
        
        # 如果有回调URL，异步发送结果
        if callback_url:
            try:
                asyncio.run(send_callback(callback_url, self.request.id, result, None))
            except Exception as e:
                logger.warning(f"发送回调失败: {str(e)}")
        
        return result
        
    except Exception as e:
        logger.error(f"推理任务执行失败: {str(e)}")
        
        # 如果有回调URL，发送错误信息
        if callback_url:
            try:
                asyncio.run(send_callback(callback_url, self.request.id, None, str(e)))
            except Exception as callback_error:
                logger.warning(f"发送错误回调失败: {str(callback_error)}")
        
        # 重试机制
        if self.request.retries < settings.MAX_RETRIES:
            raise self.retry(exc=e, countdown=2 ** self.request.retries)
        
        raise

async def send_callback(
    callback_url: str,
    task_id: str,
    result: Dict[str, Any] = None,
    error: str = None
) -> None:
    """
    异步发送回调通知
    
    Args:
        callback_url: 回调URL
        task_id: 任务ID
        result: 推理结果
        error: 错误信息
    """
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
    """
    提交推理任务
    
    Args:
        model_type: 模型类型
        input_data: 输入数据
        parameters: 推理参数
        callback_url: 回调URL
        
    Returns:
        任务ID
    """
    # 验证输入
    if not inference_service.validate_input(model_type, input_data):
        raise ValueError(f"输入数据验证失败")
    
    # 提交异步任务
    task = execute_inference_task.delay(
        model_type=model_type.value,
        input_data=input_data,
        parameters=parameters,
        callback_url=callback_url
    )
    
    # 初始化任务状态
    update_task_status(
        task.id,
        settings.TASK_STATUS_PENDING,
        model_type=model_type.value,
        input_data=input_data,
        parameters=parameters
    )
    
    return task.id
