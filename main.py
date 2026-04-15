from fastapi import FastAPI, HTTPException, Header, Request, status
from fastapi.responses import JSONResponse
from fastapi.exception_handlers import RequestValidationError
from typing import Optional, Dict, Any
from datetime import datetime
import uuid
from contextlib import asynccontextmanager

from config import settings
from models import (
    InferenceRequest,
    InferenceResponse,
    TaskResult,
    TaskListResponse,
    ErrorResponse,
    TaskStatus,
    ModelType
)
from tasks import submit_inference_task
from celery_app import get_task_info, update_task_status
from idempotency import idempotency_manager

# 任务存储（用于简单的任务列表管理）
tasks_store = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时的初始化
    yield
    # 关闭时的清理
    pass

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan
)

# 异常处理
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """HTTP异常处理"""
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            error="HTTP_ERROR",
            message=exc.detail,
            details={"status_code": exc.status_code}
        ).model_dump()
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """请求验证异常处理"""
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=ErrorResponse(
            error="VALIDATION_ERROR",
            message="请求参数验证失败",
            details={"errors": exc.errors()}
        ).model_dump()
    )

@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """通用异常处理"""
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=ErrorResponse(
            error="INTERNAL_ERROR",
            message="服务器内部错误",
            details={"error_type": type(exc).__name__}
        ).model_dump()
    )

# 健康检查接口
@app.get("/health", response_model=Dict[str, Any])
async def health_check():
    """健康检查接口"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": settings.APP_VERSION
    }

# 提交推理任务接口
@app.post(
    "/inference",
    response_model=InferenceResponse,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        400: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        500: {"model": ErrorResponse}
    }
)
async def submit_inference(
    request: Request,
    inference_request: InferenceRequest,
    x_idempotency_key: Optional[str] = Header(None, alias=settings.IDEMPOTENCY_KEY_HEADER)
):
    """
    提交模型推理任务
    
    - **model_type**: 模型类型（text-generation, image-classification, object-detection）
    - **input_data**: 输入数据
    - **parameters**: 推理参数（可选）
    - **callback_url**: 回调URL（可选）
    - **X-Idempotency-Key**: 幂等键（可选，用于防止重复提交）
    """
    try:
        # 准备请求数据用于幂等校验
        request_data = {
            "model_type": inference_request.model_type.value,
            "input_data": inference_request.input_data,
            "parameters": inference_request.parameters,
            "callback_url": inference_request.callback_url
        }
        
        # 幂等校验
        if x_idempotency_key:
            existing_result = idempotency_manager.check_and_set(x_idempotency_key, request_data)
            
            if existing_result:
                # 幂等键已存在，返回之前的结果
                if existing_result["status"] == "completed":
                    return InferenceResponse(
                        task_id=existing_result["result"]["task_id"],
                        status=TaskStatus.COMPLETED,
                        message="任务已完成（幂等校验）"
                    )
                elif existing_result["status"] == "failed":
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"任务执行失败: {existing_result.get('error', '未知错误')}"
                    )
                else:
                    # 任务正在处理中
                    return InferenceResponse(
                        task_id=existing_result.get("task_id", str(uuid.uuid4())),
                        status=TaskStatus.PROCESSING,
                        message="任务正在处理中（幂等校验）"
                    )
        
        # 提交异步任务
        task_id = submit_inference_task(
            model_type=inference_request.model_type,
            input_data=inference_request.input_data,
            parameters=inference_request.parameters,
            callback_url=inference_request.callback_url
        )
        
        # 存储任务信息
        tasks_store[task_id] = {
            "task_id": task_id,
            "model_type": inference_request.model_type.value,
            "input_data": inference_request.input_data,
            "parameters": inference_request.parameters,
            "callback_url": inference_request.callback_url,
            "created_at": datetime.utcnow()
        }
        
        # 如果有幂等键，设置结果
        if x_idempotency_key:
            idempotency_manager.set_result(
                x_idempotency_key,
                request_data,
                {"task_id": task_id, "status": "submitted"}
            )
        
        return InferenceResponse(
            task_id=task_id,
            status=TaskStatus.PENDING,
            message="任务已提交，正在排队等待处理"
        )
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        # 如果有幂等键，设置错误
        if x_idempotency_key:
            try:
                idempotency_manager.set_error(x_idempotency_key, request_data, str(e))
            except:
                pass
        raise

# 获取任务状态接口
@app.get(
    "/tasks/{task_id}",
    response_model=TaskResult,
    responses={
        404: {"model": ErrorResponse},
        500: {"model": ErrorResponse}
    }
)
async def get_task_status(task_id: str):
    """
    获取任务状态和结果
    
    - **task_id**: 任务ID
    """
    # 从Redis获取任务信息
    task_info = get_task_info(task_id)
    
    if not task_info:
        # 检查是否在本地存储中（任务刚提交但还未开始处理）
        if task_id in tasks_store:
            return TaskResult(
                task_id=task_id,
                status=TaskStatus.PENDING,
                created_at=tasks_store[task_id]["created_at"]
            )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"任务不存在: {task_id}"
        )
    
    # 解析任务信息
    status_str = task_info.get("status", "pending")
    created_at = datetime.fromisoformat(task_info.get("created_at")) if task_info.get("created_at") else None
    started_at = datetime.fromisoformat(task_info.get("started_at")) if task_info.get("started_at") else None
    completed_at = datetime.fromisoformat(task_info.get("completed_at")) if task_info.get("completed_at") else None
    
    # 计算执行时长
    duration = None
    if started_at and completed_at:
        duration = (completed_at - started_at).total_seconds()
    
    return TaskResult(
        task_id=task_id,
        status=TaskStatus(status_str),
        result=task_info.get("result"),
        error=task_info.get("error"),
        created_at=created_at,
        started_at=started_at,
        completed_at=completed_at,
        duration=duration
    )

# 获取任务列表接口
@app.get(
    "/tasks",
    response_model=TaskListResponse,
    responses={
        500: {"model": ErrorResponse}
    }
)
async def list_tasks(
    page: int = 1,
    page_size: int = 10,
    status: Optional[str] = None
):
    """
    获取任务列表
    
    - **page**: 页码（从1开始）
    - **page_size**: 每页数量
    - **status**: 任务状态过滤（可选）
    """
    # 从本地存储获取任务列表
    task_list = []
    
    for task_id, task_data in tasks_store.items():
        # 获取详细任务信息
        task_info = get_task_info(task_id)
        
        if task_info:
            status_str = task_info.get("status", "pending")
            
            # 状态过滤
            if status and status_str != status:
                continue
            
            # 解析时间
            created_at = datetime.fromisoformat(task_info.get("created_at")) if task_info.get("created_at") else task_data.get("created_at")
            started_at = datetime.fromisoformat(task_info.get("started_at")) if task_info.get("started_at") else None
            completed_at = datetime.fromisoformat(task_info.get("completed_at")) if task_info.get("completed_at") else None
            
            # 计算执行时长
            duration = None
            if started_at and completed_at:
                duration = (completed_at - started_at).total_seconds()
            
            task_list.append(TaskResult(
                task_id=task_id,
                status=TaskStatus(status_str),
                result=task_info.get("result"),
                error=task_info.get("error"),
                created_at=created_at,
                started_at=started_at,
                completed_at=completed_at,
                duration=duration
            ))
        else:
            # 任务信息不存在，使用本地存储的基本信息
            if status and "pending" != status:
                continue
            
            task_list.append(TaskResult(
                task_id=task_id,
                status=TaskStatus.PENDING,
                created_at=task_data.get("created_at")
            ))
    
    # 按创建时间排序（最新的在前）
    task_list.sort(key=lambda x: x.created_at, reverse=True)
    
    # 分页
    total = len(task_list)
    start = (page - 1) * page_size
    end = start + page_size
    paginated_tasks = task_list[start:end]
    
    return TaskListResponse(
        tasks=paginated_tasks,
        total=total,
        page=page,
        page_size=page_size
    )

# 取消任务接口
@app.delete(
    "/tasks/{task_id}",
    response_model=Dict[str, Any],
    responses={
        404: {"model": ErrorResponse},
        500: {"model": ErrorResponse}
    }
)
async def cancel_task(task_id: str):
    """
    取消任务
    
    - **task_id**: 任务ID
    """
    # 检查任务是否存在
    task_info = get_task_info(task_id)
    
    if not task_info and task_id not in tasks_store:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"任务不存在: {task_id}"
        )
    
    # 更新任务状态为已取消
    update_task_status(
        task_id,
        settings.TASK_STATUS_CANCELLED,
        cancelled_at=datetime.utcnow().isoformat()
    )
    
    return {
        "task_id": task_id,
        "status": "cancelled",
        "message": "任务已取消"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG
    )
