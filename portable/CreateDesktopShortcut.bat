@echo off
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\EndfieldSkillBar.lnk'); $s.TargetPath='%~dp0EndfieldSkillBar.exe'; $s.WorkingDirectory='%~dp0'; $s.IconLocation='%~dp0app\app.ico'; $s.Save()"
echo Desktop shortcut created.
pause
