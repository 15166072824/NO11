from fastapi import FastAPI, HTTPException, Header, Request, status, Query
from fastapi.responses import JSONResponse
from fastapi.exception_handlers import RequestValidationError
from typing import Optional, Dict, Any, List
from datetime import datetime
import uuid
from contextlib import asynccontextmanager
import asyncio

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
from celery_app import get_task_info, update_task_status, get_task_logs, log_task_event
from idempotency import idempotency_manager

tasks_store = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    yield

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan
)

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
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
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=ErrorResponse(
            error="INTERNAL_ERROR",
            message="服务器内部错误",
            details={"error_type": type(exc).__name__}
        ).model_dump()
    )

@app.get("/health", response_model=Dict[str, Any])
async def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": settings.APP_VERSION,
        "timeout_settings": {
            "task_timeout": settings.TASK_TIMEOUT,
            "task_soft_timeout": settings.TASK_SOFT_TIMEOUT
        }
    }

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
    try:
        request_data = {
            "model_type": inference_request.model_type.value,
            "input_data": inference_request.input_data,
            "parameters": inference_request.parameters,
            "callback_url": inference_request.callback_url
        }
        
        if x_idempotency_key:
            existing_result = idempotency_manager.check_and_set(x_idempotency_key, request_data)
            
            if existing_result:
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
                    return InferenceResponse(
                        task_id=existing_result.get("task_id", str(uuid.uuid4())),
                        status=TaskStatus.PROCESSING,
                        message="任务正在处理中（幂等校验）"
                    )
        
        task_id = submit_inference_task(
            model_type=inference_request.model_type,
            input_data=inference_request.input_data,
            parameters=inference_request.parameters,
            callback_url=inference_request.callback_url
        )
        
        tasks_store[task_id] = {
            "task_id": task_id,
            "model_type": inference_request.model_type.value,
            "input_data": inference_request.input_data,
            "parameters": inference_request.parameters,
            "callback_url": inference_request.callback_url,
            "created_at": datetime.utcnow()
        }
        
        if x_idempotency_key:
            idempotency_manager.set_result(
                x_idempotency_key,
                request_data,
                {"task_id": task_id, "status": "submitted"}
            )
        
        return InferenceResponse(
            task_id=task_id,
            status=TaskStatus.PENDING,
            message=f"任务已提交，超时限制: {settings.TASK_TIMEOUT}秒"
        )
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        if x_idempotency_key:
            try:
                idempotency_manager.set_error(x_idempotency_key, request_data, str(e))
            except:
                pass
        raise

@app.get(
    "/tasks/{task_id}",
    response_model=TaskResult,
    responses={
        404: {"model": ErrorResponse},
        500: {"model": ErrorResponse}
    }
)
async def get_task_status(task_id: str):
    task_info = get_task_info(task_id)
    
    if not task_info:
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
    
    status_str = task_info.get("status", "pending")
    created_at = datetime.fromisoformat(task_info.get("created_at")) if task_info.get("created_at") else None
    started_at = datetime.fromisoformat(task_info.get("started_at")) if task_info.get("started_at") else None
    completed_at = datetime.fromisoformat(task_info.get("completed_at")) if task_info.get("completed_at") else None
    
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

@app.get(
    "/tasks/{task_id}/logs",
    response_model=Dict[str, Any],
    responses={
        404: {"model": ErrorResponse},
        500: {"model": ErrorResponse}
    }
)
async def get_task_logs_endpoint(task_id: str):
    task_info = get_task_info(task_id)
    
    if not task_info and task_id not in tasks_store:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"任务不存在: {task_id}"
        )
    
    logs = get_task_logs(task_id)
    
    return {
        "task_id": task_id,
        "current_status": task_info.get("status") if task_info else "pending",
        "log_count": len(logs),
        "logs": logs
    }

@app.get(
    "/tasks",
    response_model=TaskListResponse,
    responses={
        500: {"model": ErrorResponse}
    }
)
async def list_tasks(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    status: Optional[str] = None
):
    task_list = []
    
    for task_id, task_data in tasks_store.items():
        task_info = get_task_info(task_id)
        
        if task_info:
            status_str = task_info.get("status", "pending")
            
            if status and status_str != status:
                continue
            
            created_at = datetime.fromisoformat(task_info.get("created_at")) if task_info.get("created_at") else task_data.get("created_at")
            started_at = datetime.fromisoformat(task_info.get("started_at")) if task_info.get("started_at") else None
            completed_at = datetime.fromisoformat(task_info.get("completed_at")) if task_info.get("completed_at") else None
            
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
            if status and "pending" != status:
                continue
            
            task_list.append(TaskResult(
                task_id=task_id,
                status=TaskStatus.PENDING,
                created_at=task_data.get("created_at")
            ))
    
    task_list.sort(key=lambda x: x.created_at, reverse=True)
    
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

@app.delete(
    "/tasks/{task_id}",
    response_model=Dict[str, Any],
    responses={
        404: {"model": ErrorResponse},
        500: {"model": ErrorResponse}
    }
)
async def cancel_task(task_id: str):
    task_info = get_task_info(task_id)
    
    if not task_info and task_id not in tasks_store:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"任务不存在: {task_id}"
        )
    
    update_task_status(
        task_id,
        settings.TASK_STATUS_CANCELLED,
        cancelled_at=datetime.utcnow().isoformat()
    )
    
    log_task_event(
        task_id,
        "task_cancelled_by_user",
        {"timestamp": datetime.utcnow().isoformat()}
    )
    
    return {
        "task_id": task_id,
        "status": "cancelled",
        "message": "任务已取消"
    }

@app.get(
    "/tasks/{task_id}/sync-status",
    response_model=Dict[str, Any],
    responses={
        404: {"model": ErrorResponse},
        500: {"model": ErrorResponse}
    }
)
async def sync_task_status(task_id: str):
    task_info = get_task_info(task_id)
    
    if not task_info:
        if task_id not in tasks_store:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"任务不存在: {task_id}"
            )
        return {
            "task_id": task_id,
            "status": "pending",
            "synced": True,
            "message": "任务状态已同步（pending）"
        }
    
    current_status = task_info.get("status")
    started_at = task_info.get("started_at")
    
    if current_status == "processing" and started_at:
        try:
            start_time = datetime.fromisoformat(started_at)
            elapsed = (datetime.utcnow() - start_time).total_seconds()
            
            if elapsed > settings.TASK_TIMEOUT:
                update_task_status(
                    task_id,
                    settings.TASK_STATUS_TIMEOUT,
                    error=f"任务执行超时（已运行 {elapsed:.1f}秒，限制: {settings.TASK_TIMEOUT}秒）",
                    completed_at=datetime.utcnow().isoformat(),
                    force=True
                )
                
                log_task_event(
                    task_id,
                    "status_sync_timeout",
                    {
                        "elapsed_seconds": elapsed,
                        "timeout_limit": settings.TASK_TIMEOUT
                    }
                )
                
                return {
                    "task_id": task_id,
                    "old_status": current_status,
                    "new_status": "timeout",
                    "synced": True,
                    "message": f"检测到超时，状态已更新为 timeout",
                    "elapsed_seconds": elapsed
                }
        except Exception as e:
            log_task_event(
                task_id,
                "status_sync_error",
                {"error": str(e)}
            )
    
    return {
        "task_id": task_id,
        "status": current_status,
        "synced": True,
        "message": "任务状态正常"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG
    )
