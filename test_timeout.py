import asyncio
import aiohttp
import json
import time
from datetime import datetime

BASE_URL = "http://localhost:8000"

async def test_timeout_control():
    """测试超时控制功能"""
    print("\n" + "="*70)
    print("测试: Celery任务超时控制功能验证（修复版）")
    print("="*70)
    print(f"测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    async with aiohttp.ClientSession() as session:
        print("步骤1: 检查服务健康状态...")
        async with session.get(f"{BASE_URL}/health") as response:
            result = await response.json()
            if response.status == 200 and result.get("status") == "healthy":
                print("✓ 服务运行正常")
                print(f"  超时配置: 硬限制={result['timeout_settings']['task_timeout']}秒, "
                      f"软限制={result['timeout_settings']['task_soft_timeout']}秒")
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
        print("步骤3: 等待短任务完成并检查状态...")
        for i in range(15):
            await asyncio.sleep(1)
            async with session.get(f"{BASE_URL}/tasks/{short_task_id}") as response:
                result = await response.json()
                status = result.get("status")
                print(f"  检查状态 ({i+1}/15): {status}")
                
                if status == "completed":
                    print("✓ 短任务成功完成")
                    
                    async with session.get(f"{BASE_URL}/tasks/{short_task_id}/logs") as log_response:
                        log_result = await log_response.json()
                        print(f"  任务日志数: {log_result['log_count']}")
                        if log_result['log_count'] > 0:
                            print("  ✓ 任务日志正常记录")
                    
                    break
                elif status in ["failed", "cancelled", "timeout"]:
                    print(f"✗ 短任务异常结束: {result.get('error', '未知错误')}")
                    return False
        else:
            print("✗ 短任务超时未完成")
            return False
        
        print()
        print("步骤4: 测试任务状态同步接口...")
        async with session.get(f"{BASE_URL}/tasks/{short_task_id}/sync-status") as response:
            result = await response.json()
            print(f"  状态同步结果: {result}")
            if result.get("synced"):
                print("✓ 状态同步接口正常工作")
        
        print()
        print("步骤5: 提交一个长时间任务（测试超时检测）...")
        print("  提示: 为了快速测试，建议设置环境变量 TASK_TIMEOUT=10")
        print("  然后重启Celery Worker和FastAPI服务")
        
        long_task_request = {
            "model_type": "text-generation",
            "input_data": {
                "prompt": "测试超时任务"
            },
            "parameters": {
                "_simulate_delay": 120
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
        print("步骤6: 监控长任务状态...")
        print("  这将持续监控任务状态，直到超时或完成")
        print("  按 Ctrl+C 可以跳过此步骤")
        
        start_time = time.time()
        max_wait = 60
        timeout_detected = False
        
        try:
            while time.time() - start_time < max_wait:
                elapsed = int(time.time() - start_time)
                
                async with session.get(f"{BASE_URL}/tasks/{long_task_id}") as response:
                    result = await response.json()
                    status = result.get("status")
                    error = result.get("error", "")
                    
                    print(f"  [{elapsed}秒] 状态: {status}")
                    
                    if status == "timeout":
                        print(f"\n✓ 超时机制正常工作!")
                        print(f"  任务状态: {status}")
                        print(f"  错误信息: {error}")
                        timeout_detected = True
                        break
                    elif status == "failed":
                        if "超时" in error or "timeout" in error.lower():
                            print(f"\n✓ 超时机制正常工作（通过失败状态检测）!")
                            print(f"  任务状态: {status}")
                            print(f"  错误信息: {error}")
                            timeout_detected = True
                            break
                        else:
                            print(f"\n✗ 任务失败但不是超时: {error}")
                            break
                    elif status == "completed":
                        print(f"\n⚠ 任务完成了，但应该超时失败")
                        print("  提示: 请确保超时时间设置小于模拟延迟时间")
                        break
                
                await asyncio.sleep(2)
                
                async with session.get(f"{BASE_URL}/tasks/{long_task_id}/sync-status") as sync_response:
                    sync_result = await sync_response.json()
                    if sync_result.get("new_status") == "timeout":
                        print(f"\n✓ 状态同步接口检测到超时!")
                        print(f"  同步结果: {sync_result}")
                        timeout_detected = True
                        break
                        
        except KeyboardInterrupt:
            print("\n  用户跳过了监控步骤")
        
        if not timeout_detected:
            print()
            print("="*70)
            print("超时测试说明:")
            print("="*70)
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
            print("新增的调试功能:")
            print("  - GET /tasks/{task_id}/logs - 查看任务详细日志")
            print("  - GET /tasks/{task_id}/sync-status - 手动同步任务状态")
            print("  - GET /health - 查看当前超时配置")
        
        print()
        print("步骤7: 查看长任务的详细日志...")
        async with session.get(f"{BASE_URL}/tasks/{long_task_id}/logs") as response:
            log_result = await response.json()
            print(f"  任务日志数: {log_result['log_count']}")
            if log_result['log_count'] > 0:
                print("  最近日志:")
                for log in log_result['logs'][-5:]:
                    print(f"    - {log['timestamp']}: {log['event']}")
                print("  ✓ 任务日志正常记录，便于问题排查")
        
        return timeout_detected

async def main():
    print("="*70)
    print("Celery任务超时控制测试（修复版）")
    print("="*70)
    
    try:
        success = await test_timeout_control()
        
        print()
        print("="*70)
        if success:
            print("✓ 所有超时控制测试通过!")
        else:
            print("⚠ 部分测试需要调整配置后重新验证")
        print("="*70)
        
    except Exception as e:
        print(f"\n测试过程中发生错误: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
