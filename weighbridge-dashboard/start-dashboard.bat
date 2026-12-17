@echo off
REM Starts the Plantation Dashboard. Settings are read from .env in this folder.
REM Used by the Windows Task Scheduler task (see README "Host on a local Windows server").
cd /d "%~dp0"
if not exist logs mkdir logs
if not exist demo_weighbridge.db python seed_demo_data.py >> logs\server.log 2>&1
python server.py >> logs\server.log 2>&1
