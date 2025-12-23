@echo off
chcp 65001 >nul
REM ============================================
REM AI Behavior Detection - Start Script
REM ============================================

set ENV_NAME=ai-behavior-detection

echo ============================================
echo AI Behavior Detection - Starting Service
echo ============================================

REM Check conda
where conda >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] conda not found
    exit /b 1
)

REM Check env exists
set ENV_EXISTS=0
for /f "tokens=1" %%i in ('conda env list') do (
    if "%%i"=="%ENV_NAME%" set ENV_EXISTS=1
)

if %ENV_EXISTS%==0 (
    echo [ERROR] Environment %ENV_NAME% not found, run scripts\setup_env.bat first
    exit /b 1
)

REM Activate env
echo [INFO] Activating environment: %ENV_NAME%
call conda activate %ENV_NAME%

REM Switch to project root
cd /d "%~dp0.."

REM 设置 HuggingFace 国内镜像（加速模型下载）
set HF_ENDPOINT=https://hf-mirror.com

REM Start service
echo [INFO] Starting API service...
echo.
python run_server.py
