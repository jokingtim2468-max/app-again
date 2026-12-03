@echo off
title Greenhouse setup
echo Installing Greenhouse and Greenhouse Admin...
set "APP=%LOCALAPPDATA%\Programs\Greenhouse"
set "ADM=%LOCALAPPDATA%\Programs\Greenhouse Admin"
rem Close our own apps if an older copy is running, so the files can be replaced.
taskkill /im greenhouse.exe /f >nul 2>&1
taskkill /im greenhouse-admin.exe /f >nul 2>&1
timeout /t 1 /nobreak >nul
mkdir "%APP%" 2>nul
mkdir "%ADM%" 2>nul
copy /Y "%~dp0greenhouse.exe" "%APP%\" >nul || goto fail
copy /Y "%~dp0greenhouse-admin.exe" "%ADM%\" >nul || goto fail
powershell -NoProfile -Command "$s=New-Object -ComObject WScript.Shell; $d=[Environment]::GetFolderPath('Desktop'); $m=[Environment]::GetFolderPath('Programs'); foreach($p in @(@('Greenhouse','%APP%\greenhouse.exe'),@('Greenhouse Admin','%ADM%\greenhouse-admin.exe'))){ foreach($f in @($d,$m)){ $l=$s.CreateShortcut((Join-Path $f ($p[0]+'.lnk'))); $l.TargetPath=$p[1]; $l.WorkingDirectory=(Split-Path $p[1]); $l.IconLocation=$p[1]; $l.Save() } }"
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v "Greenhouse Admin" /t REG_SZ /d "\"%ADM%\greenhouse-admin.exe\"" /f >nul
start "" "%APP%\greenhouse.exe"
start "" "%ADM%\greenhouse-admin.exe"
exit /b 0
:fail
echo Could not copy the files. Make sure you extracted the zip first, then run Install.bat again.
pause
exit /b 1
