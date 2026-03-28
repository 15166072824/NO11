from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional
import uuid
import time
from enum import Enum

app = FastAPI(title="模型推理 API", version="1.0.0")

class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"

class InferenceRequest(BaseModel):
    input_data: Dict[str, Any] = Field(..., description="模型输入数据")
    model_name: Optional[str] = Field("default_model", description="模型名称")

class TaskResponse(BaseModel):
    task_id: str
    status: TaskStatus
    created_at: float

class TaskResult(BaseModel):
    task_id: str
    status: TaskStatus
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    created_at: float
    completed_at: Optional[float] = None

tasks: Dict[str, Dict[str, Any]] = {}

def mock_model_inference(input_data: Dict[str, Any], model_name: str) -> Dict[str, Any]:
    time.sleep(3)
    return {
        "model_name": model_name,
        "prediction": "positive",
        "confidence": 0.95,
        "input_processed": True
    }

def run_inference_task(task_id: str, input_data: Dict[str, Any], model_name: str):
    try:
        tasks[task_id]["status"] = TaskStatus.RUNNING
        result = mock_model_inference(input_data, model_name)
        tasks[task_id]["result"] = result
        tasks[task_id]["status"] = TaskStatus.COMPLETED
    except Exception as e:
        tasks[task_id]["error"] = str(e)
        tasks[task_id]["status"] = TaskStatus.FAILED
    finally:
        tasks[task_id]["completed_at"] = time.time()

@app.post("/api/v1/inference", response_model=TaskResponse)
async def create_inference_task(request: InferenceRequest, background_tasks: BackgroundTasks):
    task_id = str(uuid.uuid4())
    current_time = time.time()
    
    tasks[task_id] = {
        "task_id": task_id,
        "status": TaskStatus.PENDING,
        "created_at": current_time,
        "completed_at": None,
        "result": None,
        "error": None
    }
    
    background_tasks.add_task(
        run_inference_task, task_id, request.input_data, request.model_name)
    
    return TaskResponse(
        task_id=task_id, status=TaskStatus.PENDING, created_at=current_time
    )

@app.get("/api/v1/tasks/{task_id}", response_model=TaskResult)
async def get_task_result(task_id: str):
    if task_id not in tasks:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    task = tasks[task_id]
    return TaskResult(
        task_id=task["task_id"],
        status=task["status"],
        result=task["result"],
        error=task["error"],
        created_at=task["created_at"],
        completed_at=task["completed_at"]
    )

@app.get("/api/v1/tasks", response_model=list[TaskResponse])
async def list_tasks():
    return [
        TaskResponse(
            task_id=task["task_id"],
            status=task["status"],
            created_at=task["created_at"]
        )
        for task in tasks.values()
    ]

@app.delete("/api/v1/tasks/{task_id}")
async def delete_task(task_id: str):
    if task_id not in tasks:
        raise HTTPException(status_code=404, detail="任务不存在")
    del tasks[task_id]
    return {"message": "任务已删除"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
