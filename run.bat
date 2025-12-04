@echo off
chcp 65001 >nul
echo ==================================
echo   个人账单管理系统
echo ==================================
echo.

REM 检查Python是否安装
python --version >nul 2>&1
if errorlevel 1 (
    echo 错误: 未找到Python，请先安装Python
    pause
    exit /b 1
)

REM 检查是否已安装依赖
python -c "import flask" >nul 2>&1
if errorlevel 1 (
    echo 正在安装依赖包...
    pip install -r requirements.txt
    if errorlevel 1 (
        echo 错误: 依赖安装失败
        pause
        exit /b 1
    )
    echo 依赖安装完成
    echo.
)

REM 创建必要的目录
if not exist uploads mkdir uploads
if not exist static mkdir static

echo 启动服务器...
echo 访问地址: http://localhost:5000
echo 按 Ctrl+C 停止服务器
echo.

REM 启动Flask应用
python app.py

pause
