@echo off
setlocal
if /i "%~1"=="-Help" goto usage
if "%~1"=="/?" goto usage
set "LAUNCHER=%~dp0..\src\portable_pipe_tools\unreal_plugin_updater\UpdateQuickWidgetTools.bat"
if not exist "%LAUNCHER%" (
    echo The plugin updater is missing. Synchronize the complete DefectTools checkout.
    pause
    exit /b 1
)
call "%LAUNCHER%" %*
set "UPDATER_EXIT=%ERRORLEVEL%"
endlocal & exit /b %UPDATER_EXIT%

:usage
echo UpdateQuickWidgetTools.bat [-Hero Auto^|5.8^|5.9] [-ProjectFile "path\project.uproject"]
echo Auto matches the target project. Choose 5.8 for DefectToolsDev or 5.9 for DefectToolsDev59.
echo The window opens for review. INSTALL backs up, replaces, commits and pushes the plugin.
echo Add -ValidateSource to check the source without installing or pushing.
exit /b 0
