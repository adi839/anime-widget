@echo off
echo Dezinstalez Anime Widget...
taskkill /IM AnimeWidget.exe /F >nul 2>&1
reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v AnimeWidget /f >nul 2>&1
rmdir /s /q "%LOCALAPPDATA%\Programs\AnimeWidget" >nul 2>&1
del "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Anime Widget.lnk" >nul 2>&1
set /p ANS=Sterg si setarile si cache-ul (%APPDATA%\AnimeWidget)? [d/N]
if /i "%ANS%"=="d" rmdir /s /q "%APPDATA%\AnimeWidget"
echo Gata.
pause
