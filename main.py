from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field
from typing import Dict, Optional, Any
from enum import Enum
import uuid
import time
import asyncio

app = FastAPI(title="Model Inference API Service", version="1.0.0")


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class InferenceRequest(BaseModel):
    model_name: str = Field(..., description="Name of the model to use")
    input_data: Dict[str, Any] = Field(..., description="Input data for inference")
    parameters: Optional[Dict[str, Any]] = Field(None, description="Additional parameters for the model")


class TaskResponse(BaseModel):
    task_id: str = Field(..., description="Unique ID of the task")
    status: TaskStatus = Field(..., description="Current status of the task")
    result: Optional[Dict[str, Any]] = Field(None, description="Inference result (if completed)")
    error: Optional[str] = Field(None, description="Error message (if failed)")
    created_at: float = Field(..., description="Timestamp when the task was created")
    started_at: Optional[float] = Field(None, description="Timestamp when the task started processing")
    completed_at: Optional[float] = Field(None, description="Timestamp when the task completed")


class TaskStatusResponse(BaseModel):
    task_id: str
    status: TaskStatus
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    created_at: float
    started_at: Optional[float] = None
    completed_at: Optional[float] = None


class InferenceError(Exception):
    pass


class TaskManager:
    def __init__(self):
        self.tasks: Dict[str, TaskResponse] = {}

    def create_task(self) -> TaskResponse:
        task_id = str(uuid.uuid4())
        task = TaskResponse(
            task_id=task_id,
            status=TaskStatus.PENDING,
            created_at=time.time()
        )
        self.tasks[task_id] = task
        return task

    def update_task(self, task_id: str, **kwargs) -> None:
        if task_id in self.tasks:
            task_data = self.tasks[task_id].dict()
            task_data.update(kwargs)
            self.tasks[task_id] = TaskResponse(**task_data)

    def get_task(self, task_id: str) -> Optional[TaskResponse]:
        return self.tasks.get(task_id)


task_manager = TaskManager()


async def simulate_model_inference(model_name: str, input_data: Dict[str, Any], parameters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Simulate model inference process with realistic delay"""
    await asyncio.sleep(2)  # Simulate inference time
    # Simulate different model outputs
    if model_name.lower() == "classification":
        predictions = {
            "predictions": [
                {"label": "positive", "confidence": 0.89},
                {"label": "negative", "confidence": 0.11}
            ],
            "model_version": "1.0.0"
        }
    elif model_name.lower() == "detection":
        predictions = {
            "detections": [
                {"object": "person", "confidence": 0.95, "bbox": [100, 200, 300, 400]},
                {"object": "car", "confidence": 0.87, "bbox": [50, 50, 150, 150]}
            ],
            "model_version": "1.2.0"
        }
    elif model_name.lower() == "segmentation":
        predictions = {
            "segments": [
                {"label": "background", "mask": "..."},
                {"label": "foreground", "mask": "..."}
            ],
            "model_version": "0.9.0"
        }
    else:
        predictions = {
            "result": "inference_complete",
            "input_analyzed": True,
            "output_shape": [1, 10]
        }
    
    # Include input data for verification
    predictions["input_summary"] = {
        "key_count": len(input_data),
        "sample_keys": list(input_data.keys())[:3]
    }
    
    return predictions


async def process_inference_task(task_id: str, request: InferenceRequest) -> None:
    """Background task to process inference requests"""
    try:
        # Update task status to RUNNING
        task_manager.update_task(
            task_id,
            status=TaskStatus.RUNNING,
            started_at=time.time()
        )
        
        # Execute model inference
        result = await simulate_model_inference(
            request.model_name,
            request.input_data,
            request.parameters
        )
        
        # Update task status to COMPLETED with result
        task_manager.update_task(
            task_id,
            status=TaskStatus.COMPLETED,
            result=result,
            completed_at=time.time()
        )
        
    except Exception as e:
        # Update task status to FAILED with error message
        task_manager.update_task(
            task_id,
            status=TaskStatus.FAILED,
            error=str(e),
            completed_at=time.time()
        )


@app.post("/api/v1/inference", response_model=TaskResponse)
async def create_inference_task(
    request: InferenceRequest,
    background_tasks: BackgroundTasks
):
    """
    Submit a new inference task
    
    This endpoint accepts a model name and input data, creates a task,
    and immediately returns the task ID and initial status.
    The actual inference runs asynchronously in the background.
    """
    # Create a new task with PENDING status
    task = task_manager.create_task()
    
    # Schedule the inference task to run in the background
    background_tasks.add_task(process_inference_task, task.task_id, request)
    
    return task


@app.get("/api/v1/tasks/{task_id}", response_model=TaskStatusResponse)
async def get_task_status(task_id: str):
    """
    Get the status and result of a specific task
    
    Use this endpoint to poll for task completion and retrieve results.
    """
    task = task_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
    return task


@app.get("/api/v1/health")
async def health_check():
    """Simple health check endpoint"""
    return {"status": "healthy", "service": "Model Inference API", "version": "1.0.0"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
