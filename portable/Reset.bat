@echo off
rem Reset to first-launch state (language picker + tutorial show again next start). Does not start the app.
rem Operators, rotations, images and key bindings are kept.
"%~dp0runtime\python.exe" "%~dp0app\app.py" --reset >nul 2>&1
if errorlevel 1 (echo Reset failed.) else (echo Reset done. Start the app with EndfieldSkillBar.exe.)
pause
