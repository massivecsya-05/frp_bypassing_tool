@echo off
setlocal

rem Ensure core Windows tools are available before reading registry PATH
set "PATH=%SystemRoot%\system32;%SystemRoot%;%SystemRoot%\System32\Wbem"

rem Refresh PATH from registry (fixes stale Cursor/IDE terminals after winget install)
for /f "tokens=2*" %%a in ('reg query "HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Environment" /v Path 2^>nul') do set "MachinePath=%%b"
for /f "tokens=2*" %%a in ('reg query "HKCU\Environment" /v Path 2^>nul') do set "UserPath=%%b"
if defined MachinePath set "PATH=%MachinePath%;%PATH%"
if defined UserPath set "PATH=%UserPath%;%PATH%"

cd /d "%~dp0"

where adb >nul 2>&1
if errorlevel 1 (
    echo WARNING: adb not found. Web UI will start but bypass actions may fail.
    echo Install: winget install --id Google.PlatformTools -e
)

echo FRP Bypass Tool v4.0 - Starting Web UI...
python frp_bypass.py --web
exit /b %ERRORLEVEL%
