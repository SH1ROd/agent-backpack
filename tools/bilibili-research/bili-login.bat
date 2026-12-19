@echo off
chcp 65001 >nul
python "%~dp0cli.py" login --open-image
pause
