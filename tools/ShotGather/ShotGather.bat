@echo off
setlocal
set "APP_ROOT=%~dp0"
if not exist "%APP_ROOT%runtime\pythonw.exe" (
    echo ShotGather's bundled Python is missing.
    echo Copy the entire ShotGather folder, including its runtime folder.
    pause
    exit /b 1
)
start "" /D "%APP_ROOT%" "%APP_ROOT%runtime\pythonw.exe" -B "%APP_ROOT%launch_shotgather.py" %*
endlocal
