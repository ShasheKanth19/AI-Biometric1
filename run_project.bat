@echo off
SETLOCAL EnableDelayedExpansion

:: Change directory to the script's location (biometric_auth/)
cd /d "%~dp0"

echo ========================================================
echo   Biometric Authentication Project - Setup ^& Run
echo ========================================================

:: 1. Check Python
python --version >nul 2>&1
IF %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Python is not installed or not in PATH.
    echo Please install Python 3.10+ and try again.
    pause
    exit /b
)
echo [OK] Python found.

:: 2. Create Virtual Environment
IF NOT EXIST ".venv" (
    echo [INFO] Creating virtual environment .venv ...
    python -m venv .venv
) ELSE (
    echo [INFO] Virtual environment exists.
)

:: 3. Install Dependencies
echo [INFO] Installing/Updating dependencies...
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install onnxruntime opencv-python-headless scikit-learn python-pptx fastapi uvicorn requests python-multipart
IF %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Failed to install dependencies.
    pause
    exit /b
)

:: 4. Download Models
echo [INFO] Checking models...
.venv\Scripts\python.exe scripts/download_models.py
IF %ERRORLEVEL% NEQ 0 (
    echo [WARNING] Model download script encountered an error. 
    echo Please check models/ directory manually.
)

:: 5. Create Test Images
echo [INFO] Creating test images...
.venv\Scripts\python.exe scripts/create_test_images.py

:: 6. Run Phase 1 Demo (CLI)
echo.
echo ========================================================
echo   Running Phase 1: CLI Demo
echo ========================================================
.venv\Scripts\python.exe scripts/demo_phase1_onnx.py --img1 samples/sample1.jpg --img2 samples/sample2.jpg

:: 7. Run Combined Project (Server + Frontend)
echo.
echo ========================================================
echo   Running Combined Project (Backend + React UI)
echo ========================================================
echo Starting server at http://127.0.0.1:8000
echo The User Interface will open automatically in your browser...
echo [PRESS CTRL+C TO STOP SERVER]
echo.
start http://127.0.0.1:8000
.venv\Scripts\python.exe -m uvicorn server.app:app --host 0.0.0.0 --port 8000 --reload

pause
