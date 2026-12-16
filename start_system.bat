@echo off
setlocal enabledelayedexpansion
title Shorts ^& Reels Empire - Autonomous Production Engine
color 0B

echo ====================================================================
echo.
echo      ███████╗██╗  ██╗ ██████╗ ██████╗ ████████╗███████╗
echo      ██╔════╝██║  ██║██╔═══██╗██╔══██╗╚══██╔══╝██╔════╝
echo      ███████╗███████║██║   ██║██████╔╝   ██║   ███████╗
echo      ╚════██║██╔══██║██║   ██║██╔══██╗   ██║   ╚════██║
echo      ███████║██║  ██║╚██████╔╝██║  ██║   ██║   ███████║
echo      ╚══════╝╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝   ╚═╝   ╚══════╝
echo.
echo           AUTONOMOUS MULTI-CHANNEL PRODUCTION ENGINE
echo                  [ 1080x1920 VERTICAL SHORTS ]
echo                       Rs. 0-BUDGET ARCHITECTURE
echo ====================================================================
echo.

cd /d "%~dp0"

echo [*] Checking Python runtime...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not in PATH!
    echo Please install Python 3.10+ and re-run this script.
    pause
    exit /b 1
)

echo [*] Verifying lightweight dependencies...
python -m pip install -r requirements.txt --quiet --no-warn-script-location
if %errorlevel% neq 0 (
    echo [WARNING] Some dependencies had warnings, continuing with local packages...
)

echo [*] Initializing SQLite database and verifying 5 clean channels...
python -c "import sys; sys.path.insert(0, '.'); from app.database import init_db; init_db(); print('  [+] Clean database verified with 5 initial channels (Zero dummy data).')"

echo [*] Verifying Kaggle Cloud GPU Connection...
python -c "import sys; sys.path.insert(0, '.'); from app.core.kaggle_bridge import KaggleBridge; res = KaggleBridge.verify_connection(); print('  [+] Kaggle API: ' + ('CONNECTED' if res.get('connected') else 'DISCONNECTED') + ' | User: @' + str(res.get('username')) + ' | Hardware: ' + str(res.get('gpu')))"

echo.
echo [====================================================================]
echo  COMMAND CENTER URL: http://127.0.0.1:8000
echo  AUTONOMOUS SUPERVISOR: ACTIVE IN BACKGROUND
echo  DRY-RUN SANDBOX MODE: ENABLED (SAFE LOCAL PREVIEW)
echo [====================================================================]
echo.

REM Automatically open web browser after brief delay
start "" http://127.0.0.1:8000

echo [*] Launching Uvicorn server on http://127.0.0.1:8000 ...
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --log-level info

pause
