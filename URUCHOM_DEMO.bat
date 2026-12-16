@echo off
cd /d "%~dp0"
python yeti_demo.py
if errorlevel 1 pause
