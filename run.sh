#!/bin/bash

# 个人账单管理系统启动脚本

echo "=================================="
echo "  个人账单管理系统"
echo "=================================="
echo ""

# 检查Python是否安装
if ! command -v python3 &> /dev/null; then
    echo "错误: 未找到Python3，请先安装Python"
    exit 1
fi

# 检查是否已安装依赖
if ! python3 -c "import flask" 2>/dev/null; then
    echo "正在安装依赖包..."
    pip3 install -r requirements.txt
    if [ $? -ne 0 ]; then
        echo "错误: 依赖安装失败"
        exit 1
    fi
    echo "依赖安装完成"
    echo ""
fi

# 创建必要的目录
mkdir -p uploads
mkdir -p static

echo "启动服务器..."
echo "访问地址: http://localhost:5000"
echo "按 Ctrl+C 停止服务器"
echo ""

# 启动Flask应用
python3 app.py
