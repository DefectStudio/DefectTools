@echo off
setlocal
set "LAUNCHER=%~dp0..\src\portable_pipe_tools\unreal_plugin_updater\UpdateQuickWidgetTools.bat"
if not exist "%LAUNCHER%" (
    echo The plugin updater is missing. Synchronize the complete DefectTools checkout.
    pause
    exit /b 1
)
call "%LAUNCHER%" %*
set "UPDATER_EXIT=%ERRORLEVEL%"
endlocal & exit /b %UPDATER_EXIT%
