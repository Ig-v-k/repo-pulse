@echo off
rem Entry point for Windows Task Scheduler: update.cmd with output appended to data\update.log
cd /d "%~dp0"
if not exist data mkdir data
echo ==== %date% %time% >> data\update.log
call "%~dp0update.cmd" >> data\update.log 2>&1
