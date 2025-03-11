#!/bin/bash

echo "Starting Bluesky Firehose with Metrics Visualization..."
echo
echo "This may take a moment to set up all components."
echo

# Make the script executable if needed
if [ ! -x "$0" ]; then
    chmod +x "$0"
fi

# Run the Python script
python3 start.py

# Check if an error occurred
if [ $? -ne 0 ]; then
    echo
    echo "An error occurred. Press Enter to exit."
    read
fi 