@echo off
setlocal
cd /d "%~dp0"

echo Building FRP Bypass Tool Windows executable...
echo.

where python >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found.
    pause
    exit /b 1
)

python -m pip install --upgrade pip pyinstaller -q
python -m pip install -r requirements.txt -q

pyinstaller --noconfirm frp_bypass.spec

if errorlevel 1 (
    echo.
    echo Build failed.
    pause
    exit /b 1
)

echo.
echo Build complete: dist\FRP Bypass Tool\FRP Bypass Tool.exe
echo Run launch_app.bat for development, or use the dist folder for distribution.
pause
