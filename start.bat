@echo off
echo ========================================
echo 模型推理API服务启动脚本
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

echo 检查依赖包...
pip show fastapi >nul 2>&1
if errorlevel 1 (
    echo [警告] 依赖包未安装，正在安装...
    pip install -r requirements.txt
    if errorlevel 1 (
        echo [错误] 依赖包安装失败
        exit /b 1
    )
)
echo [OK] 依赖包已安装
echo.

echo ========================================
echo 服务启动说明
echo ========================================
echo.
echo 请确保Redis服务已启动（默认端口: 6379）
echo.
echo 启动步骤:
echo 1. 启动Celery Worker（新终端窗口）
echo 2. 启动FastAPI服务
echo.
echo ========================================
echo.

echo 正在启动FastAPI服务...
echo.
echo 服务地址: http://localhost:8000
echo API文档: http://localhost:8000/docs
echo.
echo 按 Ctrl+C 停止服务
echo.

python main.py
