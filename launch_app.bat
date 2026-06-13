@echo off
setlocal EnableDelayedExpansion
title FRP Bypass Tool v4.0

rem Ensure core Windows tools are available
set "PATH=%SystemRoot%\system32;%SystemRoot%;%SystemRoot%\System32\Wbem"

rem Refresh PATH from registry
for /f "tokens=2*" %%a in ('reg query "HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Environment" /v Path 2^>nul') do set "MachinePath=%%b"
for /f "tokens=2*" %%a in ('reg query "HKCU\Environment" /v Path 2^>nul') do set "UserPath=%%b"
if defined MachinePath set "PATH=%MachinePath%;%PATH%"
if defined UserPath set "PATH=%UserPath%;%PATH%"

cd /d "%~dp0"

echo.
echo  ========================================
echo   FRP Bypass Tool v4.0 - Windows App
echo  ========================================
echo.

where python >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found. Install from https://python.org
    pause
    exit /b 1
)

where adb >nul 2>&1
if errorlevel 1 (
    echo NOTE: adb not found - install Android Platform Tools:
    echo   winget install --id Google.PlatformTools -e
    echo.
)

echo Starting web interface...
echo Open http://127.0.0.1:8765 in your browser if it does not open automatically.
echo Press Ctrl+C to stop.
echo.

python frp_bypass.py --web
exit /b %ERRORLEVEL%
