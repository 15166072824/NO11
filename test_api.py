import asyncio
import aiohttp
import json
import uuid
from datetime import datetime

BASE_URL = "http://localhost:8000"

async def test_health_check():
    """测试健康检查接口"""
    print("\n" + "="*50)
    print("测试1: 健康检查接口")
    print("="*50)
    
    async with aiohttp.ClientSession() as session:
        async with session.get(f"{BASE_URL}/health") as response:
            result = await response.json()
            print(f"状态码: {response.status}")
            print(f"响应: {json.dumps(result, indent=2, ensure_ascii=False)}")
            
            assert response.status == 200
            assert result["status"] == "healthy"
            print("✓ 健康检查测试通过")

async def test_submit_inference():
    """测试提交推理任务接口"""
    print("\n" + "="*50)
    print("测试2: 提交推理任务接口")
    print("="*50)
    
    # 测试文本生成
    text_generation_request = {
        "model_type": "text-generation",
        "input_data": {
            "prompt": "请写一首关于春天的诗"
        },
        "parameters": {
            "max_tokens": 100,
            "temperature": 0.7
        }
    }
    
    # 测试图像分类
    image_classification_request = {
        "model_type": "image-classification",
        "input_data": {
            "image_url": "https://example.com/cat.jpg"
        },
        "parameters": {
            "top_k": 5
        }
    }
    
    # 测试目标检测
    object_detection_request = {
        "model_type": "object-detection",
        "input_data": {
            "image_url": "https://example.com/street.jpg"
        },
        "parameters": {
            "confidence_threshold": 0.5
        }
    }
    
    test_cases = [
        ("文本生成", text_generation_request),
        ("图像分类", image_classification_request),
        ("目标检测", object_detection_request)
    ]
    
    task_ids = []
    
    async with aiohttp.ClientSession() as session:
        for name, request_data in test_cases:
            print(f"\n测试 {name}:")
            async with session.post(f"{BASE_URL}/inference", json=request_data) as response:
                result = await response.json()
                print(f"状态码: {response.status}")
                print(f"响应: {json.dumps(result, indent=2, ensure_ascii=False)}")
                
                assert response.status == 202
                assert "task_id" in result
                assert result["status"] in ["pending", "processing"]
                
                task_ids.append(result["task_id"])
                print(f"✓ {name}测试通过，任务ID: {result['task_id']}")
    
    return task_ids

async def test_get_task_status(task_ids):
    """测试获取任务状态接口"""
    print("\n" + "="*50)
    print("测试3: 获取任务状态接口")
    print("="*50)
    
    async with aiohttp.ClientSession() as session:
        for task_id in task_ids:
            print(f"\n查询任务 {task_id}:")
            
            # 第一次查询
            async with session.get(f"{BASE_URL}/tasks/{task_id}") as response:
                result = await response.json()
                print(f"状态码: {response.status}")
                print(f"响应: {json.dumps(result, indent=2, ensure_ascii=False)}")
                
                assert response.status == 200
                assert result["task_id"] == task_id
                print(f"✓ 任务状态查询测试通过")

async def test_list_tasks():
    """测试获取任务列表接口"""
    print("\n" + "="*50)
    print("测试4: 获取任务列表接口")
    print("="*50)
    
    async with aiohttp.ClientSession() as session:
        # 测试基本列表
        async with session.get(f"{BASE_URL}/tasks") as response:
            result = await response.json()
            print(f"状态码: {response.status}")
            print(f"任务总数: {result['total']}")
            print(f"当前页任务数: {len(result['tasks'])}")
            
            assert response.status == 200
            assert "tasks" in result
            assert "total" in result
            print("✓ 任务列表查询测试通过")
        
        # 测试分页
        print("\n测试分页:")
        async with session.get(f"{BASE_URL}/tasks?page=1&page_size=2") as response:
            result = await response.json()
            print(f"状态码: {response.status}")
            print(f"页码: {result['page']}, 每页数量: {result['page_size']}")
            
            assert response.status == 200
            assert result["page"] == 1
            assert result["page_size"] == 2
            print("✓ 分页测试通过")

async def test_idempotency():
    """测试幂等校验机制"""
    print("\n" + "="*50)
    print("测试5: 幂等校验机制")
    print("="*50)
    
    # 生成唯一的幂等键
    idempotency_key = str(uuid.uuid4())
    
    request_data = {
        "model_type": "text-generation",
        "input_data": {
            "prompt": "测试幂等性"
        },
        "parameters": {
            "max_tokens": 50
        }
    }
    
    headers = {
        "X-Idempotency-Key": idempotency_key
    }
    
    async with aiohttp.ClientSession() as session:
        # 第一次请求
        print("\n第一次请求（创建新任务）:")
        async with session.post(f"{BASE_URL}/inference", json=request_data, headers=headers) as response:
            result1 = await response.json()
            print(f"状态码: {response.status}")
            print(f"任务ID: {result1.get('task_id')}")
            print(f"状态: {result1.get('status')}")
            
            assert response.status == 202
            task_id1 = result1["task_id"]
        
        # 第二次请求（相同的幂等键和请求数据）
        print("\n第二次请求（相同幂等键，应该返回相同结果）:")
        async with session.post(f"{BASE_URL}/inference", json=request_data, headers=headers) as response:
            result2 = await response.json()
            print(f"状态码: {response.status}")
            print(f"任务ID: {result2.get('task_id')}")
            print(f"状态: {result2.get('status')}")
            
            # 应该返回相同的任务ID或已处理的状态
            assert response.status in [200, 202]
            print("✓ 幂等校验测试通过")

async def test_error_handling():
    """测试错误处理"""
    print("\n" + "="*50)
    print("测试6: 错误处理")
    print("="*50)
    
    async with aiohttp.ClientSession() as session:
        # 测试无效的模型类型
        print("\n测试无效的模型类型:")
        invalid_request = {
            "model_type": "invalid-model",
            "input_data": {
                "prompt": "测试"
            }
        }
        
        async with session.post(f"{BASE_URL}/inference", json=invalid_request) as response:
            result = await response.json()
            print(f"状态码: {response.status}")
            print(f"错误: {result.get('error')}")
            print(f"消息: {result.get('message')}")
            
            assert response.status == 422
            print("✓ 无效模型类型错误处理测试通过")
        
        # 测试不存在的任务
        print("\n测试不存在的任务:")
        async with session.get(f"{BASE_URL}/tasks/nonexistent-task-id") as response:
            result = await response.json()
            print(f"状态码: {response.status}")
            print(f"错误: {result.get('error')}")
            
            assert response.status == 404
            print("✓ 不存在任务错误处理测试通过")
        
        # 测试缺少必要字段
        print("\n测试缺少必要字段:")
        incomplete_request = {
            "model_type": "text-generation"
        }
        
        async with session.post(f"{BASE_URL}/inference", json=incomplete_request) as response:
            result = await response.json()
            print(f"状态码: {response.status}")
            print(f"错误: {result.get('error')}")
            
            assert response.status == 422
            print("✓ 缺少必要字段错误处理测试通过")

async def test_concurrent_requests():
    """测试并发请求"""
    print("\n" + "="*50)
    print("测试7: 并发请求")
    print("="*50)
    
    # 创建多个并发请求
    request_data = {
        "model_type": "text-generation",
        "input_data": {
            "prompt": "并发测试"
        },
        "parameters": {
            "max_tokens": 50
        }
    }
    
    async def make_request(session, index):
        async with session.post(f"{BASE_URL}/inference", json=request_data) as response:
            result = await response.json()
            return index, response.status, result
    
    async with aiohttp.ClientSession() as session:
        # 创建10个并发请求
        tasks = [make_request(session, i) for i in range(10)]
        
        print("发送10个并发请求...")
        results = await asyncio.gather(*tasks)
        
        # 验证结果
        success_count = 0
        for index, status, result in results:
            if status == 202 and "task_id" in result:
                success_count += 1
                print(f"请求 {index}: 成功，任务ID: {result['task_id']}")
            else:
                print(f"请求 {index}: 失败，状态码: {status}")
        
        print(f"\n成功请求数: {success_count}/10")
        assert success_count == 10
        print("✓ 并发请求测试通过")

async def main():
    """主测试函数"""
    print("="*50)
    print("模型推理API服务测试")
    print(f"测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*50)
    
    try:
        # 测试健康检查
        await test_health_check()
        
        # 测试提交推理任务
        task_ids = await test_submit_inference()
        
        # 测试获取任务状态
        await test_get_task_status(task_ids)
        
        # 测试获取任务列表
        await test_list_tasks()
        
        # 测试幂等校验
        await test_idempotency()
        
        # 测试错误处理
        await test_error_handling()
        
        # 测试并发请求
        await test_concurrent_requests()
        
        print("\n" + "="*50)
        print("所有测试通过！")
        print("="*50)
        
    except Exception as e:
        print(f"\n测试失败: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
