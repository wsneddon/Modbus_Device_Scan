#!/bin/bash
# Build Windows executable from macOS using Docker

echo "Building Windows executable using Docker..."

# Create output directory
mkdir -p dist/windows

# Build Docker image
docker build -f Dockerfile.windows -t modbus-poller-windows .

# Run container and extract executable
docker run --rm -v "$(pwd)/dist/windows:/output" modbus-poller-windows

echo "Windows executable created: dist/windows/ModbusDeviceScan.exe"
