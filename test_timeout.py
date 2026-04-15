import asyncio
import aiohttp
import json
import time
from datetime import datetime

BASE_URL = "http://localhost:8000"

async def test_timeout_control():
    """测试超时控制功能"""
    print("\n" + "="*60)
    print("测试: Celery任务超时控制功能验证")
    print("="*60)
    print(f"测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    async with aiohttp.ClientSession() as session:
        print("步骤1: 检查服务健康状态...")
        async with session.get(f"{BASE_URL}/health") as response:
            result = await response.json()
            if response.status == 200 and result.get("status") == "healthy":
                print("✓ 服务运行正常")
            else:
                print("✗ 服务异常，请确保FastAPI和Celery Worker都已启动")
                return False
        
        print()
        print("步骤2: 提交一个短时间任务（验证正常流程）...")
        short_task_request = {
            "model_type": "text-generation",
            "input_data": {
                "prompt": "测试短任务"
            },
            "parameters": {
                "_simulate_delay": 2
            }
        }
        
        async with session.post(f"{BASE_URL}/inference", json=short_task_request) as response:
            result = await response.json()
            if response.status == 202:
                short_task_id = result["task_id"]
                print(f"✓ 短任务已提交，任务ID: {short_task_id}")
            else:
                print(f"✗ 提交短任务失败: {result}")
                return False
        
        print()
        print("步骤3: 等待短任务完成...")
        for i in range(10):
            await asyncio.sleep(1)
            async with session.get(f"{BASE_URL}/tasks/{short_task_id}") as response:
                result = await response.json()
                status = result.get("status")
                print(f"  检查状态 ({i+1}/10): {status}")
                
                if status == "completed":
                    print("✓ 短任务成功完成")
                    break
                elif status in ["failed", "cancelled", "timeout"]:
                    print(f"✗ 短任务异常结束: {result.get('error', '未知错误')}")
                    return False
        else:
            print("✗ 短任务超时未完成")
            return False
        
        print()
        print("步骤4: 提交一个长时间任务（测试超时机制）...")
        print("  注意: 此测试需要配置较短的超时时间（如10秒）")
        print("  可以通过环境变量 TASK_TIMEOUT=10 来设置")
        
        long_task_request = {
            "model_type": "text-generation",
            "input_data": {
                "prompt": "测试超时任务"
            },
            "parameters": {
                "_simulate_delay": 60
            }
        }
        
        async with session.post(f"{BASE_URL}/inference", json=long_task_request) as response:
            result = await response.json()
            if response.status == 202:
                long_task_id = result["task_id"]
                print(f"✓ 长任务已提交，任务ID: {long_task_id}")
            else:
                print(f"✗ 提交长任务失败: {result}")
                return False
        
        print()
        print("步骤5: 监控长任务状态，等待超时触发...")
        print("  这可能需要一些时间，取决于配置的超时时间")
        
        start_time = time.time()
        timeout_detected = False
        
        for i in range(60):
            await asyncio.sleep(1)
            elapsed = int(time.time() - start_time)
            
            async with session.get(f"{BASE_URL}/tasks/{long_task_id}") as response:
                result = await response.json()
                status = result.get("status")
                error = result.get("error", "")
                
                print(f"  已等待 {elapsed}秒，状态: {status}")
                
                if status in ["failed", "cancelled"]:
                    if "超时" in error or "timeout" in error.lower() or "TimeLimit" in error:
                        print(f"\n✓ 超时机制正常工作!")
                        print(f"  任务状态: {status}")
                        print(f"  错误信息: {error}")
                        timeout_detected = True
                        break
                    else:
                        print(f"\n✗ 任务失败但不是超时: {error}")
                        return False
                elif status == "completed":
                    print(f"\n✗ 任务完成了，但应该超时失败")
                    print("  提示: 请确保超时时间设置小于模拟延迟时间")
                    print("  可以通过设置环境变量 TASK_TIMEOUT=10 来测试")
                    return False
        
        if not timeout_detected:
            print()
            print("="*60)
            print("超时测试说明:")
            print("="*60)
            print()
            print("如果您看到此消息，说明超时可能没有在测试时间内触发。")
            print()
            print("要正确测试超时功能，请按以下步骤操作:")
            print()
            print("1. 设置较短的超时时间（重启服务前设置）:")
            print("   Windows PowerShell:")
            print("     $env:TASK_TIMEOUT=10")
            print("   Windows CMD:")
            print("     set TASK_TIMEOUT=10")
            print("   Linux/Mac:")
            print("     export TASK_TIMEOUT=10")
            print()
            print("2. 重启Celery Worker和FastAPI服务")
            print()
            print("3. 再次运行此测试脚本")
            print()
            print("当前配置的超时时间可能较长（默认300秒），")
            print("所以测试需要等待更长时间才能看到超时效果。")
        
        return timeout_detected

async def main():
    print("="*60)
    print("Celery任务超时控制测试")
    print("="*60)
    
    try:
        success = await test_timeout_control()
        
        print()
        print("="*60)
        if success:
            print("✓ 所有超时控制测试通过!")
        else:
            print("⚠ 部分测试需要调整配置后重新验证")
        print("="*60)
        
    except Exception as e:
        print(f"\n测试过程中发生错误: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
