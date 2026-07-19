#!/usr/bin/env python3
"""
Build script for creating Windows executable of Modbus Device Scan
"""
import subprocess
import sys
import os

def build_executable():
    """Build Windows executable using PyInstaller"""
    
    # Main script path
    main_script = "src/modbus_device_scan/pyModbusPollDevice.py"
    
    # PyInstaller command
    cmd = [
        "pyinstaller",
        "--onefile",                    # Single executable file
        "--windowed",                   # No console window (for GUI)
        "--name=ModbusDeviceScan",    # Executable name
        "--add-data=templates;templates",  # Include template files
        "--hidden-import=tkinter",      # Ensure Tkinter is included
        "--hidden-import=pandas",       # Ensure pandas is included
        "--hidden-import=pymodbus",     # Ensure pymodbus is included
        main_script
    ]
    
    print("Building Windows executable...")
    print(f"Command: {' '.join(cmd)}")
    
    try:
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        print("Build successful!")
        print("Executable location: dist/ModbusDeviceScan.exe")
        return True
    except subprocess.CalledProcessError as e:
        print(f"Build failed: {e}")
        print(f"Error output: {e.stderr}")
        return False

if __name__ == "__main__":
    build_executable()
