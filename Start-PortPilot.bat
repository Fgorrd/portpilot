@echo off
chcp 65001 >nul
title PortPilot
cd /d "%~dp0"
where python >nul 2>nul
if %errorlevel%==0 (
  python portpilot.py --menu
) else (
  where py >nul 2>nul
  if %errorlevel%==0 (
    py -3 portpilot.py --menu
  ) else (
    echo Python ?? ??????. ?????????? Python 3.9+ ? https://python.org
    echo.
    pause
    exit /b 1
  )
)
echo.
pause
