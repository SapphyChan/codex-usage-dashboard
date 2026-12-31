@echo off
cd /d "%~dp0"
python collect.py
if errorlevel 1 (
  echo Update failed. See status.txt.
  pause
)
