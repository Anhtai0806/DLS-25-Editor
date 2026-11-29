@echo off
cd /d "%~dp0"
runtime\python\python.exe editor.py
if errorlevel 1 pause
