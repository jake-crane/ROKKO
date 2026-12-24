@echo off
rem Starts ROKKO. Double-click this file, or run .\play from a terminal.
rem If Godot moves, set a GODOT environment variable to the full path of its .exe.
setlocal
set "NAME=Godot_v4.8-stable_win64.exe"

if defined GODOT if exist "%GODOT%" goto found
set "GODOT="
for %%G in ("%NAME%") do if not "%%~$PATH:G"=="" set "GODOT=%%~$PATH:G"
if defined GODOT if not exist "%GODOT%\" goto found
set "GODOT=%USERPROFILE%\game-development\%NAME%\%NAME%"
if exist "%GODOT%" goto found

echo Could not find %NAME%.
echo Set a GODOT environment variable to its full path and try again.
pause
exit /b 1

:found
if not exist "%~dp0.godot\imported\" (
    echo Preparing the game files. This only happens the first time...
    "%GODOT%" --headless --path "%~dp0." --import
)
start "" "%GODOT%" --path "%~dp0." %*
