@echo off
setlocal
title Brook scanner
cd /d "%~dp0"

call :findpython
if defined PYEXE goto run

echo Brook's scanner needs Python 3, and this computer doesn't have it yet.
echo Python is free and comes from python.org. Nothing else is needed.
echo.
where winget >nul 2>nul
if errorlevel 1 goto manual
choice /c YN /n /m "Install Python now? Windows will download it from python.org. [Y/N] "
if errorlevel 2 goto manual
echo.
winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
if errorlevel 1 goto failed
call :findpython
if defined PYEXE goto run
echo.
echo Python is installed, but this window can't see it yet.
echo Close this window and double-click "Scan (Windows).bat" again.
goto end

:run
"%PYEXE%" %PYARGS% "scanner\brook_scan.py" %*
if errorlevel 1 goto end
echo.
echo Opening the viewer. Press "Add Library" there and pick the file named above.
start "" "brook.html"
goto end

:failed
echo.
echo The install didn't finish.
:manual
echo.
echo To install Python yourself: get it from https://www.python.org/downloads/
echo (the default install is fine), then double-click this file again.
choice /c YN /n /m "Open that page now? [Y/N] "
if errorlevel 2 goto end
start "" "https://www.python.org/downloads/"

:end
echo.
pause
exit /b

:findpython
rem Sets PYEXE (and PYARGS) if a working Python 3 exists. Looks in the usual
rem install folders too, because a fresh install isn't on this window's PATH.
set "PYEXE="
set "PYARGS="
py -3 --version >nul 2>nul
if not errorlevel 1 set "PYEXE=py" & set "PYARGS=-3" & exit /b
python --version >nul 2>nul
if not errorlevel 1 set "PYEXE=python" & exit /b
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*" "%ProgramFiles%\Python3*") do if exist "%%D\python.exe" set "PYEXE=%%D\python.exe"
exit /b
