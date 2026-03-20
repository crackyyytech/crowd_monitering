#!/bin/bash

echo "========================================"
echo "Crowd Monitoring System - Quick Start"
echo "========================================"
echo ""

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo "ERROR: Python 3 is not installed"
    echo "Please install Python 3.8 or higher"
    exit 1
fi

echo "[1/4] Checking dependencies..."
if ! python3 -c "import flask" &> /dev/null; then
    echo "Installing dependencies..."
    pip3 install -r requirements.txt
else
    echo "Dependencies already installed"
fi

echo ""
echo "[2/4] Checking configuration..."
if [ ! -f config.json ]; then
    echo "Creating config.json from template..."
    cp config.example.json config.json
    echo "Please edit config.json with your settings"
fi

echo ""
echo "[3/4] Creating directories..."
mkdir -p snapshots
mkdir -p exports

echo ""
echo "[4/4] Starting application..."
echo ""
echo "========================================"
echo "Application starting..."
echo "Main Dashboard: http://127.0.0.1:5000"
echo "Analytics: http://127.0.0.1:5000/analytics"
echo "========================================"
echo ""
echo "Press Ctrl+C to stop the server"
echo ""

python3 app.py
