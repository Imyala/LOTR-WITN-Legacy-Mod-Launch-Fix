@echo off
setlocal
rem ============================================================
rem  War in the North - Launch Fix (graphics card selection)
rem  Author:  Imyala
rem  Version: 0.3.3 (test build)
rem  Home:    https://github.com/Imyala/LOTR-WITN-Legacy-Mod-Launch-Fix
rem  Licensed under MIT. Copyright (c) 2026 Imyala.
rem  Keep this header intact in forks and redistributions.
rem ============================================================
rem  TEST VARIANT: the game picks the chip with the most video memory even
rem  when that chip only reaches DirectX 12 feature level 11 (an NVIDIA MX110,
rem  MX130, 9xxM beside built-in graphics).  install-gpufix.bat is the normal
rem  install.
rem  Written without goto labels and without ( ) blocks on purpose, so it
rem  works whichever line endings the file arrives with.
cd /d "%~dp0"
title War in the North - Launch Fix 0.3.3 (test build) - other chip

set WITN_ERR=
set PY=
if not exist witn.exe set WITN_ERR=nogame
if not defined WITN_ERR if not exist witn_gpufix.py set WITN_ERR=nofiles

rem --- find a Python 3 that actually runs ("where python" can find the
rem     Microsoft Store placeholder, which is not Python at all)
if not defined WITN_ERR py -3 -c "import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)" >nul 2>&1 && set PY=py -3
if not defined WITN_ERR if not defined PY python -c "import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)" >nul 2>&1 && set PY=python
if not defined WITN_ERR if not defined PY python3 -c "import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)" >nul 2>&1 && set PY=python3
if not defined WITN_ERR if not defined PY set WITN_ERR=nopython

if not defined WITN_ERR %PY% witn_gpufix.py --older-chip
if not defined WITN_ERR if errorlevel 1 set WITN_ERR=failed

if "%WITN_ERR%"=="nogame" echo.
if "%WITN_ERR%"=="nogame" echo   witn.exe is not in this folder.
if "%WITN_ERR%"=="nogame" echo   Copy every file from this package into your game folder, the one
if "%WITN_ERR%"=="nogame" echo   that contains witn.exe, then run this again from there:
if "%WITN_ERR%"=="nogame" echo       ...\steamapps\common\LORWIN
if "%WITN_ERR%"=="nogame" echo   If you double-clicked this inside the zip: extract the zip first.

if "%WITN_ERR%"=="nofiles" echo.
if "%WITN_ERR%"=="nofiles" echo   witn_gpufix.py is missing from this folder.
if "%WITN_ERR%"=="nofiles" echo   Copy EVERY file from the package into the game folder.

if "%WITN_ERR%"=="nopython" echo.
if "%WITN_ERR%"=="nopython" echo   Python 3 was not found, or the "python" on this PC is only the
if "%WITN_ERR%"=="nopython" echo   Microsoft Store placeholder.
if "%WITN_ERR%"=="nopython" echo   Install it from https://www.python.org/downloads/ and tick
if "%WITN_ERR%"=="nopython" echo   "Add python.exe to PATH" on the first page of the installer,
if "%WITN_ERR%"=="nopython" echo   then close this window and run this again.

if "%WITN_ERR%"=="failed" echo.
if "%WITN_ERR%"=="failed" echo   The fix did not finish - the message above says why.
if "%WITN_ERR%"=="failed" echo   If you ask for help, copy this whole window.

echo.
pause
if defined WITN_ERR exit /b 1
exit /b 0
