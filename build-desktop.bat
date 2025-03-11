@echo off
echo Starting Bluesky Notifications Dashboard build process...
echo.

:: Check for Node.js
where node >nul 2>nul
if %ERRORLEVEL% neq 0 (
    echo ERROR: Node.js is not installed or not in PATH.
    echo Please install Node.js from https://nodejs.org/
    exit /b 1
)

:: Run the build script
echo Running build script...
node build-desktop.js

if %ERRORLEVEL% neq 0 (
    echo.
    echo Build process failed.
    exit /b 1
) else (
    echo.
    echo Build process completed successfully.
    echo Executable files can be found in the dist folder.
)

pause 