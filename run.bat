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
    echo ERROR: adb not found. Install Android Platform Tools:
    echo   winget install --id Google.PlatformTools -e
    echo Then run this script again.
    exit /b 1
)

where fastboot >nul 2>&1
if errorlevel 1 (
    echo ERROR: fastboot not found. Install Android Platform Tools:
    echo   winget install --id Google.PlatformTools -e
    echo Then run this script again.
    exit /b 1
)

python frp_bypass.py
exit /b %ERRORLEVEL%
