@echo off
echo ========================================
echo Celery Worker 启动脚本
echo ========================================
echo.

echo 检查Python环境...
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未找到Python，请先安装Python 3.8+
    exit /b 1
)
echo [OK] Python环境正常
echo.

echo 检查Redis连接...
python -c "import redis; r = redis.from_url('redis://localhost:6379/0'); r.ping(); print('Redis连接成功')" >nul 2>&1
if errorlevel 1 (
    echo [警告] 无法连接到Redis，请确保Redis服务已启动
    echo.
    echo 提示: 如果使用Docker，可以运行:
    echo   docker run -d -p 6379:6379 redis
    echo.
) else (
    echo [OK] Redis连接正常
)
echo.

echo ========================================
echo 正在启动Celery Worker...
echo ========================================
echo.
echo Worker配置:
echo   - 并发数: 4
echo   - 日志级别: INFO
echo   - 池类型: solo (Windows兼容)
echo.
echo 按 Ctrl+C 停止Worker
echo.

celery -A celery_app worker --loglevel=info --concurrency=4 --pool=solo
