@echo off
echo Starting Bluesky Firehose with Metrics Visualization...
echo.
echo This may take a moment to set up all components.
echo.
python start.py
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo An error occurred. Press any key to exit.
    pause > nul
) 