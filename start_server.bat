@echo off
chcp 65001 > nul
title Stockl Backend Server

echo ============================================
echo   Stockl Backend Server Launcher
echo ============================================
echo.

:: 포트 8000에서 실행 중인 기존 프로세스 확인 및 종료
echo [1/3] 포트 8000 사용 중인 프로세스 확인 중...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8000 ^| findstr LISTENING') do (
    echo [!] 기존 서버 프로세스 발견 (PID: %%a) - 종료 중...
    taskkill /F /PID %%a > nul 2>&1
    if !errorlevel! == 0 (
        echo [OK] 기존 서버 프로세스가 종료되었습니다.
    ) else (
        echo [WARN] 프로세스 종료에 실패했습니다. 수동으로 확인해 주세요.
    )
)

:: 아무 프로세스도 없으면 그냥 넘어감
netstat -ano | findstr :8000 | findstr LISTENING > nul 2>&1
if %errorlevel% neq 0 (
    echo [OK] 포트 8000이 비어 있습니다.
)

echo.
echo [2/3] 백엔드 디렉토리로 이동 중...
cd /d "%~dp0backend"
if not exist "venv\Scripts\python.exe" (
    echo [ERROR] venv\Scripts\python.exe 를 찾을 수 없습니다.
    echo         backend 디렉토리에 가상환경이 설치되어 있는지 확인해 주세요.
    pause
    exit /b 1
)

echo.
echo [3/3] 서버를 시작합니다...
echo       URL: http://localhost:8000
echo       API Docs: http://localhost:8000/docs
echo.
echo 서버를 중지하려면 Ctrl+C 를 누르세요.
echo ============================================
echo.

venv\Scripts\python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

echo.
echo [서버가 종료되었습니다]
pause
