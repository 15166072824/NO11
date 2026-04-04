from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import uuid
import time
import threading
from typing import Dict, Any, Optional
from enum import Enum


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class InferenceRequest(BaseModel):
    model_name: str
    input_data: Dict[str, Any]
    timeout: Optional[int] = 60


class InferenceResponse(BaseModel):
    task_id: str
    status: TaskStatus
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    created_at: float
    updated_at: float


app = FastAPI(title="Model Inference API", version="1.0.0")

tasks: Dict[str, InferenceResponse] = {}
task_lock = threading.Lock()


def run_inference(task_id: str, request: InferenceRequest):
    try:
        with task_lock:
            if task_id not in tasks:
                return
            tasks[task_id].status = TaskStatus.RUNNING
            tasks[task_id].updated_at = time.time()

        time.sleep(2)

        result = {
            "model": request.model_name,
            "input_size": len(str(request.input_data)),
            "inference_time": 1.5,
            "output": {
                "prediction": "sample_result",
                "confidence": 0.95
            }
        }

        with task_lock:
            if task_id in tasks:
                tasks[task_id].status = TaskStatus.COMPLETED
                tasks[task_id].result = result
                tasks[task_id].updated_at = time.time()

    except Exception as e:
        with task_lock:
            if task_id in tasks:
                tasks[task_id].status = TaskStatus.FAILED
                tasks[task_id].error = str(e)
                tasks[task_id].updated_at = time.time()


@app.post("/inference", response_model=InferenceResponse)
async def create_inference_task(request: InferenceRequest):
    task_id = str(uuid.uuid4())
    current_time = time.time()
    
    task = InferenceResponse(
        task_id=task_id,
        status=TaskStatus.PENDING,
        created_at=current_time,
        updated_at=current_time
    )
    
    with task_lock:
        tasks[task_id] = task
    
    thread = threading.Thread(target=run_inference, args=(task_id, request))
    thread.daemon = True
    thread.start()
    
    return task


@app.get("/inference/{task_id}", response_model=InferenceResponse)
async def get_inference_status(task_id: str):
    with task_lock:
        if task_id not in tasks:
            raise HTTPException(status_code=404, detail="Task not found")
        return tasks[task_id]


@app.delete("/inference/{task_id}")
async def delete_task(task_id: str):
    with task_lock:
        if task_id not in tasks:
            raise HTTPException(status_code=404, detail="Task not found")
        del tasks[task_id]
    return {"message": "Task deleted successfully"}


@app.get("/health")
async def health_check():
    return {"status": "healthy", "timestamp": time.time()}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
