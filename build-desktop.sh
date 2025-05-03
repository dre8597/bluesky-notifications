#!/usr/bin/env bash

echo "Starting Bluesky Notifications Dashboard build process..."
echo ""

# Check for Node.js
if ! command -v node &> /dev/null; then
    echo "ERROR: Node.js is not installed or not in PATH."
    echo "Please install Node.js from https://nodejs.org/"
    exit 1
fi

# Check for build type argument
BUILD_TYPE="default"
if [ "$1" == "--arm" ]; then
    BUILD_TYPE="arm"
    echo "Building specifically for ARM architecture..."
    npm run build:mac-arm
elif [ "$1" == "--universal" ]; then
    BUILD_TYPE="universal"
    echo "Building for both Intel and ARM architectures (will create separate packages)..."
    # Build for both architectures separately
    echo "Building for Intel architecture (x64)..."
    npm run build:mac
    
    echo "Building for ARM architecture (arm64)..."
    npm run build:mac-arm
    
    echo "Both builds completed. You can find them in the dist folder."
else
    # Use our new build-detect.js script for automatic architecture detection
    echo "Detecting system architecture and building accordingly..."
    node build-detect.js
fi

if [ $? -ne 0 ]; then
    echo ""
    echo "Build process failed."
    exit 1
else
    echo ""
    echo "Build process completed successfully."
    echo "Executable files can be found in the dist folder."
fi 