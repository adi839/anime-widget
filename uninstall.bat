@echo off
echo Uninstalling Anime Widget...
taskkill /IM AnimeWidget.exe /F >nul 2>&1
reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v AnimeWidget /f >nul 2>&1
reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run" /v AnimeWidget /f >nul 2>&1
rmdir /s /q "%LOCALAPPDATA%\Programs\AnimeWidget" >nul 2>&1
del "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Anime Widget.lnk" >nul 2>&1
set /p ANS=Also delete your settings and cache (%APPDATA%\AnimeWidget)? [y/N]
if /i "%ANS%"=="y" rmdir /s /q "%APPDATA%\AnimeWidget"
echo Done.
pause
