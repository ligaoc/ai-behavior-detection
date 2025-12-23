@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul
REM ============================================
REM AI Behavior Detection - Environment Setup (Idempotent)
REM ============================================

set ENV_NAME=ai-behavior-detection
set PYTHON_VERSION=3.10

echo ============================================
echo AI Behavior Detection - Environment Setup
echo ============================================

REM Switch to project root
cd /d "%~dp0.."

REM Check conda
call conda --version >nul 2>&1
if !errorlevel! neq 0 (
    echo [ERROR] conda not found, please install Anaconda or Miniconda
    exit /b 1
)

REM Check if env exists by trying to activate it
call conda activate %ENV_NAME% >nul 2>&1
if !errorlevel! neq 0 (
    echo [INFO] Creating conda environment: %ENV_NAME% ^(Python %PYTHON_VERSION%^)
    call conda create -n %ENV_NAME% python=%PYTHON_VERSION% -y
    if !errorlevel! neq 0 (
        echo [ERROR] Failed to create environment
        exit /b 1
    )
    call conda activate %ENV_NAME%
) else (
    echo [INFO] Environment %ENV_NAME% exists, skip creation
)

REM Now we are in the target environment, check packages directly
echo [INFO] Checking PyTorch...
python -c "import torch" >nul 2>&1
if !errorlevel! neq 0 (
    echo [INFO] Installing PyTorch ^(CUDA 12.4^)...
    pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu124
) else (
    echo [INFO] PyTorch already installed, skip
)

echo [INFO] Checking dependencies...
python -c "import uvicorn" >nul 2>&1
if !errorlevel! neq 0 (
    echo [INFO] Installing dependencies...
    pip install --upgrade pip
    REM 先安装兼容版本的 numpy (boxmot 需要 numpy<2.0)
    pip install "numpy>=1.24.0,<2.0.0"
    pip install -r requirements.txt
    pip install -e .
) else (
    echo [INFO] Dependencies already installed, skip
)

REM Install BoxMOT for multi-object tracking with ReID
echo [INFO] Checking BoxMOT...
python -c "import boxmot" >nul 2>&1
if !errorlevel! neq 0 (
    echo [INFO] Installing BoxMOT ^(Multi-Object Tracking with ReID^)...
    pip install boxmot
) else (
    echo [INFO] BoxMOT already installed, skip
)

REM Create directories
if not exist "logs" mkdir logs
if not exist "outputs" mkdir outputs
if not exist "models" mkdir models

REM Download models
echo [INFO] Checking models...
python scripts/download_models.py

REM Download ReID model for tracking
echo [INFO] Checking ReID model...
python scripts/download_reid_model.py --model osnet_x0_25_msmt17.pt

echo ============================================
echo [DONE] Environment setup complete!
echo.
echo Usage:
echo   Activate: conda activate %ENV_NAME%
echo   Start:    scripts\start.bat
echo.
echo Tracking Algorithm: BoTSORT with ReID
echo ReID Model: osnet_x0_25_msmt17.pt
echo ============================================

call conda deactivate
endlocal
