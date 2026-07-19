#!/usr/bin/env python3
"""Convert modbus-poller template JSON to pymodbus 3.x simulator config."""
import json
import sys


def convert(template_path, defaults_path=None, device_id=1):
    with open(template_path) as f:
        template = json.load(f)

    # Determine register range and function codes from groups or segments
    all_registers = set()
    used_function_codes = set()
    for group in template.get("groups", []):
        start = group["registerStart"]
        count = group["registerCount"]
        used_function_codes.add(group.get("modbusFunctionCode", 3))
        for i in range(count):
            all_registers.add(start + i)
    for segment in template.get("segments", []):
        fc = segment.get("modbusFunctionCode", "3")
        used_function_codes.add(int(fc))
        for reg in segment.get("associatedRegisterOrder", []):
            all_registers.add(int(reg))

    max_reg = max(all_registers) + 10 if all_registers else 1000

    # Load defaults if provided
    defaults_map = {}
    invalid_registers = []
    if defaults_path:
        with open(defaults_path) as f:
            defaults_data = json.load(f)
        # Support "invalid" key for exception 2 (ILLEGAL_ADDRESS)
        if isinstance(defaults_data, dict) and "registers" in defaults_data:
            defaults_map = defaults_data["registers"]
            invalid_registers = defaults_data.get("invalid", [])
        else:
            defaults_map = defaults_data

    # Build uint16 entries with default values
    uint16_entries = []
    write_entries = []
    for addr in sorted(all_registers):
        val = defaults_map.get(str(addr), 0)
        if isinstance(val, str):
            val = int(val, 0)
        uint16_entries.append({"addr": addr, "value": val})
        write_entries.append(addr)

    # Exception 2 (ILLEGAL_ADDRESS): mark all registers NOT in template as invalid
    # This makes the device behave like a real device that only has specific registers
    all_addrs_in_block = set(range(max_reg))
    auto_invalid = sorted(all_addrs_in_block - all_registers)
    invalid_registers = invalid_registers + auto_invalid

    # Exception 1 (ILLEGAL_FUNCTION): set unused block sizes to 0
    # Only works reliably with shared blocks disabled when multiple FCs are used
    # With single FC, use shared blocks to avoid address mapping issues
    if len(used_function_codes) == 1:
        co_size = max_reg
        di_size = max_reg
        hr_size = max_reg
        ir_size = max_reg
        shared_blocks = True
    else:
        co_size = max_reg if 1 in used_function_codes else 0
        di_size = max_reg if 2 in used_function_codes else 0
        hr_size = max_reg if 3 in used_function_codes else 0
        ir_size = max_reg if 4 in used_function_codes else 0
        shared_blocks = False
        if not any([co_size, di_size, hr_size, ir_size]):
            hr_size = max_reg

    # Build pymodbus simulator config
    config = {
        "server_list": {
            "server": {
                "comm": "tcp",
                "host": "0.0.0.0",
                "port": 502,
                "ignore_missing_devices": False,
                "framer": "socket",
                "identity": {
                    "VendorName": template.get("template", "Simulated Device"),
                    "ProductCode": "SIM",
                    "ProductName": template.get("template", "Simulated Device"),
                    "ModelName": template.get("template", "Simulated Device"),
                    "MajorMinorRevision": "1.0.0"
                }
            }
        },
        "device_list": {
            "device": {
                "setup": {
                    "co size": co_size,
                    "di size": di_size,
                    "hr size": hr_size,
                    "ir size": ir_size,
                    "shared blocks": shared_blocks,
                    "type exception": False,
                    "defaults": {
                        "value": {
                            "bits": 0, "uint16": 0, "uint32": 0,
                            "float32": 0.0, "string": " "
                        },
                        "action": {
                            "bits": None, "uint16": None, "uint32": None,
                            "float32": None, "string": None
                        }
                    }
                },
                "invalid": invalid_registers,
                "write": write_entries,
                "bits": [],
                "uint16": uint16_entries,
                "uint32": [],
                "float32": [],
                "string": [],
                "repeat": []
            }
        }
    }
    return config


if __name__ == "__main__":
    template_path = sys.argv[1]
    defaults_path = sys.argv[2] if len(sys.argv) > 2 else None
    output_path = sys.argv[3] if len(sys.argv) > 3 else "/tmp/simulator_config.json"
    device_id = int(sys.argv[4]) if len(sys.argv) > 4 else 1

    config = convert(template_path, defaults_path, device_id)
    with open(output_path, "w") as f:
        json.dump(config, f, indent=2)
    print(f"Generated config: {output_path} (device_id={device_id})")
