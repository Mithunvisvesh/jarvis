@echo off
title JARVIS Orchestration Mesh
color 0A
cd /d "%~dp0"

echo [JARVIS] Synchronizing dependencies via uv...
call uv sync
if %ERRORLEVEL% neq 0 (
    echo [JARVIS] [ERROR] Failed to sync python environment.
    pause
    exit /b %ERRORLEVEL%
)

cd frontend
if not exist node_modules (
    echo [JARVIS] Installing frontend packages...
    call npm ci
    if errorlevel 1 (
        echo [JARVIS] [ERROR] Frontend install failed. Jarvis needs Node.js 20.19 or newer, or 22.12 or newer.
        cd ..
        pause
        exit /b 1
    )
)

echo [JARVIS] Building frontend assets...
call npm run build
if %ERRORLEVEL% neq 0 (
    echo [JARVIS] [ERROR] Frontend build failed.
    cd ..
    pause
    exit /b %ERRORLEVEL%
)
cd ..

echo [JARVIS] Starting FastAPI Backend on port 8001...
start "JARVIS Backend Server" %JARVIS_WINDOWS% uv run uvicorn server:app --port 8001

echo [JARVIS] Starting Frontend Preview on port 4173...
start "JARVIS Frontend Preview" %JARVIS_WINDOWS% npm run preview --prefix frontend

echo ============================================================
echo    JARVIS COLLABORATIVE AGENT CORE RUNNING
echo.
echo    * Backend Endpoint: http://localhost:8001
echo    * Frontend Dashboard: http://localhost:4173
echo    * Developer Mode: Activate in Settings/SYSTEM
echo ============================================================
echo To stop Jarvis, close the two windows named JARVIS. This window can be closed now.
if not defined JARVIS_ONE_CLICK pause
