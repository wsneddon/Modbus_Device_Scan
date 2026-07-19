#!/usr/bin/env python3
"""
Create distribution package for Modbus Device Scan
"""
import os
import shutil
import zipfile
from pathlib import Path

def create_distribution():
    """Create distribution package with executable and sample files"""
    
    dist_dir = Path("distribution")
    if dist_dir.exists():
        shutil.rmtree(dist_dir)
    
    dist_dir.mkdir()
    
    # Copy executable
    exe_path = Path("dist/ModbusDeviceScan.exe")
    if exe_path.exists():
        shutil.copy2(exe_path, dist_dir / "ModbusDeviceScan.exe")
        print("✓ Copied executable")
    else:
        print("✗ Executable not found. Run build first.")
        return False
    
    # Copy sample files
    sample_files = [
        "templates/regList.csv",
        "templates/example_config.json",
        "README.md",
        "doc/USER_MANUAL.md"
    ]
    
    for file_path in sample_files:
        if Path(file_path).exists():
            dest = dist_dir / Path(file_path).name
            shutil.copy2(file_path, dest)
            print(f"✓ Copied {file_path}")
    
    # Create ZIP package
    zip_path = "ModbusDeviceScan_Distribution.zip"
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for file_path in dist_dir.rglob('*'):
            if file_path.is_file():
                arcname = file_path.relative_to(dist_dir)
                zipf.write(file_path, arcname)
    
    print(f"✓ Created distribution package: {zip_path}")
    return True

if __name__ == "__main__":
    create_distribution()
