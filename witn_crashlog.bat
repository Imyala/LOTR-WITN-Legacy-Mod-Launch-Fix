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
rem  You never need to run this yourself.  With the Launch Fix installed the
rem  game starts it, with no window, each time the game starts.  It watches
rem  that one run of the game, writes launch-fix-crash-log.txt if the game
rem  crashes, and ends when the game ends.
rem  Written without goto labels and without ( ) blocks on purpose, so it
rem  works whichever line endings the file arrives with.
cd /d "%~dp0"
set PY=
py -3 -c "import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)" >nul 2>&1 && set PY=py -3
if not defined PY python -c "import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)" >nul 2>&1 && set PY=python
if not defined PY python3 -c "import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)" >nul 2>&1 && set PY=python3
if defined PY if exist witn_crashlog.py %PY% witn_crashlog.py --game
exit /b 0
