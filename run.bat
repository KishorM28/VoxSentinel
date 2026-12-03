
@echo off
setlocal
cd /d "%~dp0"

echo ==========================================
echo          VOXSENTINEL RUNNER
echo ==========================================

echo.
echo [1/4] Checking Python...
python --version
if errorlevel 1 goto error

echo.
echo [2/4] Validating dependencies...
python -m pip check
if errorlevel 1 goto error

echo.
echo [3/4] Running automated tests...
python -m pytest -q
if errorlevel 1 goto error

echo.
echo [4/4] Running policy evaluation...
python benchmarks/evaluate_policies.py
if errorlevel 1 goto error

echo.
echo ==========================================
echo Starting VoxSentinel API...
echo API: http://127.0.0.1:8000
echo ==========================================

if not defined VOXSENTINEL_API_KEY (
    set VOXSENTINEL_API_KEY=voxsentinel-local-test-key
)

python -m uvicorn src.voiceguard.main:app --host 127.0.0.1 --port 8000
exit /b %errorlevel%

:error
echo.
echo ERROR: Execution failed.
exit /b 1
