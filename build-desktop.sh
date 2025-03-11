#!/usr/bin/env bash

echo "Starting Bluesky Notifications Dashboard build process..."
echo ""

# Check for Node.js
if ! command -v node &> /dev/null; then
    echo "ERROR: Node.js is not installed or not in PATH."
    echo "Please install Node.js from https://nodejs.org/"
    exit 1
fi

# Run the build script
echo "Running build script..."
node build-desktop.js

if [ $? -ne 0 ]; then
    echo ""
    echo "Build process failed."
    exit 1
else
    echo ""
    echo "Build process completed successfully."
    echo "Executable files can be found in the dist folder."
fi 