@echo off
cd /d "%~dp0"
python yeti_edytor.py
if errorlevel 1 pause
