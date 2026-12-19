@echo off
chcp 65001 >nul
python "%~dp0cli.py" menu
if errorlevel 1 pause
