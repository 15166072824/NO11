# 模型推理API服务

这是一个基于FastAPI的纯后端API服务，用于处理模型推理请求并返回结构化结果。

## 功能特点

- 接收模型推理请求
- 异步执行推理任务
- 返回任务状态和结果
- 提供任务查询接口
- 包含健康检查端点

## 技术栈

- Python 3.7+
- FastAPI
- Uvicorn
- Pydantic

## 安装依赖

```bash
pip install -r requirements.txt
```

## 启动服务

```bash
uvicorn main:app --reload
```

服务将在 http://localhost:8000 上运行。

## API端点

### 1. 启动推理任务

**POST /api/v1/inference**

请求体示例：
```json
{
  "model_id": "model-123",
  "inputs": {
    "text": "Hello world"
  },
  "parameters": {
    "temperature": 0.7
  }
}
```

响应示例：
```json
{
  "task_id": "123e4567-e89b-12d3-a456-426614174000",
  "status": "running"
}
```

### 2. 查询任务状态

**GET /api/v1/tasks/{task_id}**

响应示例：
```json
{
  "id": "123e4567-e89b-12d3-a456-426614174000",
  "status": "completed",
  "result": {
    "model_id": "model-123",
    "outputs": {
      "predictions": ["class1", "class2"],
      "scores": [0.95, 0.05]
    },
    "metadata": {
      "inference_time": 2.0,
      "model_version": "1.0.0"
    }
  },
  "error": null,
  "created_at": 1620000000.0
}
```

### 3. 列出所有任务

**GET /api/v1/tasks**

响应示例：
```json
[
  {
    "id": "123e4567-e89b-12d3-a456-426614174000",
    "status": "completed",
    "input": {...},
    "result": {...},
    "error": null,
    "created_at": 1620000000.0
  }
]
```

### 4. 健康检查

**GET /health**

响应示例：
```json
{
  "status": "healthy"
}
```

## 任务状态说明

- `pending`: 任务已创建但尚未开始
- `running`: 任务正在执行中
- `completed`: 任务执行成功，结果已生成
- `failed`: 任务执行失败，错误信息已记录

## 注意事项

- 本服务使用内存存储任务信息，重启服务后任务数据会丢失
- 实际使用时应根据需要修改模型推理逻辑，替换为真实的模型调用
- 可根据需求扩展输入输出模型，支持更多参数和返回值
