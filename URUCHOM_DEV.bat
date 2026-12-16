@echo off
cd /d "%~dp0"
python yeti_dev.py
if errorlevel 1 pause
