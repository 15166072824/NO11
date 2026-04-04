from fastapi import FastAPI, BackgroundTasks, HTTPException
from pydantic import BaseModel
import time
import asyncio
import uuid

app = FastAPI()

# 任务状态枚举
class TaskStatus(str):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"

# 任务存储
class TaskStore:
    def __init__(self):
        self.tasks = {}
    
    def create_task(self, input_data):
        task_id = str(uuid.uuid4())
        self.tasks[task_id] = {
            "id": task_id,
            "status": TaskStatus.PENDING,
            "input": input_data,
            "result": None,
            "error": None,
            "created_at": time.time()
        }
        return task_id
    
    def get_task(self, task_id):
        return self.tasks.get(task_id)
    
    def update_task_status(self, task_id, status):
        if task_id in self.tasks:
            self.tasks[task_id]["status"] = status
            return True
        return False
    
    def update_task_result(self, task_id, result):
        if task_id in self.tasks:
            self.tasks[task_id]["result"] = result
            self.tasks[task_id]["status"] = TaskStatus.COMPLETED
            return True
        return False
    
    def update_task_error(self, task_id, error):
        if task_id in self.tasks:
            self.tasks[task_id]["error"] = error
            self.tasks[task_id]["status"] = TaskStatus.FAILED
            return True
        return False

task_store = TaskStore()

# 输入输出模型
class InferenceRequest(BaseModel):
    model_id: str
    inputs: dict
    parameters: dict = {}

class InferenceResponse(BaseModel):
    task_id: str
    status: str

class TaskStatusResponse(BaseModel):
    id: str
    status: str
    result: dict = None
    error: str = None
    created_at: float

# 模拟模型推理函数
async def run_inference(task_id, model_id, inputs, parameters):
    try:
        # 模拟推理过程
        await asyncio.sleep(2)  # 模拟推理时间
        
        # 生成模拟结果
        result = {
            "model_id": model_id,
            "outputs": {
                "predictions": ["class1", "class2"],
                "scores": [0.95, 0.05]
            },
            "metadata": {
                "inference_time": 2.0,
                "model_version": "1.0.0"
            }
        }
        
        # 更新任务结果
        task_store.update_task_result(task_id, result)
    except Exception as e:
        # 更新任务错误
        task_store.update_task_error(task_id, str(e))

# API 端点
@app.post("/api/v1/inference", response_model=InferenceResponse)
async def start_inference(request: InferenceRequest, background_tasks: BackgroundTasks):
    # 创建任务
    task_id = task_store.create_task({
        "model_id": request.model_id,
        "inputs": request.inputs,
        "parameters": request.parameters
    })
    
    # 更新任务状态为运行中
    task_store.update_task_status(task_id, TaskStatus.RUNNING)
    
    # 在后台执行推理
    background_tasks.add_task(
        run_inference,
        task_id,
        request.model_id,
        request.inputs,
        request.parameters
    )
    
    # 返回任务ID和状态
    return InferenceResponse(
        task_id=task_id,
        status=TaskStatus.RUNNING
    )

@app.get("/api/v1/tasks/{task_id}", response_model=TaskStatusResponse)
async def get_task_status(task_id: str):
    task = task_store.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    return TaskStatusResponse(
        id=task["id"],
        status=task["status"],
        result=task["result"],
        error=task["error"],
        created_at=task["created_at"]
    )

@app.get("/api/v1/tasks")
async def list_tasks():
    return list(task_store.tasks.values())

@app.get("/")
async def root():
    return {"message": "Model Inference API Service"}

@app.get("/health")
async def health_check():
    return {"status": "healthy"}
