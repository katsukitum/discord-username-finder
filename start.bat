@echo off
chcp 65001 >nul
title Discord Username Finder
mode con: cols=88 lines=32 >nul 2>&1
python "%~dp0checker.py"
if errorlevel 1 (
    echo.
    echo Python error. Press any key to exit...
    pause >nul
)
