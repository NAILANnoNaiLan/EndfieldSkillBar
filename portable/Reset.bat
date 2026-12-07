@echo off
rem Reset to first-launch state: language picker + tutorial show again.
rem Operators, rotations, images and key bindings are kept.
start "" "%~dp0runtime\pythonw.exe" "%~dp0app\app.py" --reset
