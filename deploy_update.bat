@echo off
setlocal
:: Lay duong dan thu muc hien tai cua file .bat
set "CURRENT_DIR=%~dp0"

echo ============================================
echo   IPv6 Monitor - Cap nhat code len Server
echo ============================================
echo.
echo Dang upload code tu: %CURRENT_DIR%
echo Len Server 34.143.166.39 ...
echo.

:: Upload file main.py va thu muc frontend su dung duong dan tuong doi
:: -q de chay che do silent, -r de copy thu muc
scp -o StrictHostKeyChecking=no "%CURRENT_DIR%main.py" root@34.143.166.39:/opt/ipv6-monitor/
scp -o StrictHostKeyChecking=no -r "%CURRENT_DIR%frontend" root@34.143.166.39:/opt/ipv6-monitor/

echo.
echo Dang khoi dong lai dich vu tren Server...
ssh -o StrictHostKeyChecking=no root@34.143.166.39 "systemctl restart ipv6-monitor"

echo.
echo ============================================
echo   HOAN TAT! Code moi da duoc cap nhat.
echo ============================================
pause
