@echo off
rem Windows launcher for update.py (fetch + collect + pages). Machine-local settings go to local.cmd (not in git), e.g.
rem   set REPO_PULSE_CONFIG=C:\path\to\profile\project.json
cd /d "%~dp0"
if exist "%~dp0local.cmd" call "%~dp0local.cmd"
python update.py %*
