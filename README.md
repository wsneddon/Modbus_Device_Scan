# Modbus Device Scan

A Python tool for scanning and troubleshooting Modbus TCP devices using CSV configuration files.

## Overview

Modbus Device Scan is a troubleshooting and monitoring tool designed for industrial automation environments. It polls Modbus TCP devices and displays register values in a formatted table, supporting a wide range of data types, bit field operations, and enum value mapping.

**Key Features:**
- GUI and command-line interfaces
- Single poll and continuous polling modes
- CSV-driven register configuration
- Extensive data type support (16/32/64-bit integers, floats, ASCII, bitmaps, and more)
- Bit field extraction and manipulation
- Enum value mapping
- Register offset adjustment for testing
- Network connectivity validation (ping pre-check)
- Detailed Modbus exception reporting
- CSV and Excel export of poll results

## Intended Users

- **Industrial Automation Engineers**: Device monitoring and validation
- **Controls Engineers**: Device commissioning and troubleshooting
- **Field Service Technicians**: Field support and diagnostics

## Installation

### Prerequisites

- Python 3.8 or higher
- Network access to Modbus TCP devices

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Dependencies

- `pymodbus>=3.0.0` - Modbus TCP client library
- `prettytable>=3.0.0` - Table formatting for CLI output
- `pandas>=1.5.0` - Data export (CSV/Excel)
- `numpy>=1.21.0` - Numerical operations and data type conversions

## Usage

### Graphical User Interface (Default)

The GUI launches by default:

```bash
python src/modbus_device_scan/pyModbusPollDevice.py
```

#### GUI with Pre-configured Settings

```bash
python src/modbus_device_scan/pyModbusPollDevice.py -ip 192.168.1.100 -fp config.csv
```

#### GUI Features

- **File Browser**: Select CSV configuration files (displays abbreviated path)
- **Connection Settings**: IP address, port (default: 502), device ID (1-247), register offset (None/-1/+1)
- **Input Validation**: Real-time validation of all connection parameters
- **Poll Device**: Single-poll button to read all configured registers
- **Template Preview**: Loads register list from CSV before polling
- **Status Display**: Connection status and error messages
- **Export**: File menu with CSV and Excel export options
- **Settings Menu**: Log management and register offset configuration
- **Help**: Built-in usage guide

### Command Line Interface

```bash
python src/modbus_device_scan/pyModbusPollDevice.py --no-gui -ip 192.168.1.100 -fp config.csv
```

### Command Line Options

| Option | Description | Default |
|--------|-------------|---------|
| `-ip, --ipaddress` | IP address of Modbus device | 172.20.178.235 |
| `-fp, --filepath` | Path to CSV configuration file | regList.csv |
| `-pf, --poll_frequency` | Poll frequency in seconds | 2.0 |
| `-pc, --poll_continuous` | Continuous polling mode (True/False) | True |
| `-gui, --gui_mode` | Launch GUI (default behavior) | True |
| `--no-gui` | Disable GUI, use command-line mode | - |
| `--offset` | Register offset adjustment (None/-1/+1) | None |
| `--device` | Modbus device/slave ID (1-247) | 1 |
| `--logs` | Log management (purge/day/week/keep) | day |

## Configuration

### CSV File Format

```csv
Associated Register Order,Standard Attribute Name,Vendor Attribute Name,Conversion Method,Modbus Function Code,Units,Enum
100,Temperature,TEMP_01,uint_16,3,°C,
101,Voltage L1,V_L1_N,float,3,V,
200.1,Breaker Status,CB_STATUS,is_bit_set,3,,1_on_0_off
300,Energy Total,ENERGY_KWH,uint_32,3,kWh,
```

### CSV Columns

| Column | Description | Required |
|--------|-------------|----------|
| Associated Register Order | Register address. Use `.N` suffix for bit fields, comma-separated for multi-register | Yes |
| Standard Attribute Name | Descriptive name for the data point | Yes |
| Vendor Attribute Name | Vendor-specific attribute name | No |
| Conversion Method | Data conversion method (see below) | Yes |
| Modbus Function Code | Modbus function code (1-4) | Yes |
| Units | Engineering units (°C, V, A, kWh, etc.) | No |
| Enum | Enum mapping string (e.g., `1_on_0_off`) | No |

### Supported Conversion Methods

#### Standard Types
- `uint_16` / `int_16`: 16-bit unsigned/signed integer
- `uint_32` / `int_32`: 32-bit unsigned/signed integer (2 registers)
- `uint_64` / `int_64`: 64-bit unsigned/signed integer (4 registers)
- `uint_8` / `int_8`: 8-bit unsigned/signed integer
- `float`: 32-bit IEEE 754 floating point (2 registers)
- `double`: 64-bit IEEE 754 floating point (4 registers)
- `bool`: Boolean (1 = True, 0 = False)
- `ascii`: ASCII string from registers

#### Bit Operations
- `is_bit_set`: Extract specific bit from register
- `is_bit_set_invert`: Extract and invert specific bit
- `uint_16_invert`: Inverted binary logic (0→1, 1→0)
- `bitmap`: Display register as bitmap

#### Device-Specific
- `abb_ekip_*`: ABB Ekip breaker conversions (curve type, trip cause, etc.)
- `eaton_*`: Eaton meter conversions (date, energy)
- `schneider_date_time`: Schneider Electric datetime
- `kohler_date` / `kohler_time`: Kohler generator date/time
- `ascii_janitza_device_time`: Janitza meter timestamp
- `ascii_flores_vfi_event_timestamp`: Flores VFI event timestamp
- `cummins_generator_op_state`: Cummins generator operating state

#### Multi-Register Math
- `2_reg_mod10` / `3_reg_mod10` / `4_reg_mod10`: Modulus-10 precision
- `*_mod10_reverse`: Reverse byte order modulus-10

### Modbus Function Codes

| Code | Function | Description |
|------|----------|-------------|
| 1 | Read Coils | Binary outputs |
| 2 | Read Discrete Inputs | Binary inputs |
| 3 | Read Holding Registers | Read/write registers (most common) |
| 4 | Read Input Registers | Read-only registers |

### Enum Mapping

Define value-to-label mappings in the Enum column using underscore-separated pairs:

```
1_on_0_off          → 1="on", 0="off"
0_closed_1_open     → 0="closed", 1="open"
```

## Examples

### Single Poll (CLI)

```bash
python src/modbus_device_scan/pyModbusPollDevice.py --no-gui -ip 192.168.1.100 -fp device_config.csv -pc False
```

### Continuous Polling (CLI)

```bash
python src/modbus_device_scan/pyModbusPollDevice.py --no-gui -ip 192.168.1.100 -fp device_config.csv -pf 5.0
```

### GUI with Custom Device ID and Offset

```bash
python src/modbus_device_scan/pyModbusPollDevice.py -ip 10.0.1.50 -fp breaker.csv --device 5 --offset -1
```

## Output Format

Results display in a table with these columns:

| Column | Description |
|--------|-------------|
| Name | Descriptive name for the data point |
| Description | Vendor-specific attribute name |
| Type | Register type (Holding Register, Input Register, etc.) |
| Address | Register address (with bit number if applicable) |
| Value | Converted value (with enum mapping if configured) |
| Conversion Method | Data conversion method used |
| MB Function # | Modbus function code |
| ENG unit | Engineering units |
| Raw Values | Raw register values in hexadecimal |

## Error Handling

The tool handles:

- **Network errors**: Ping pre-check detects unreachable hosts quickly
- **Modbus exceptions**: Displays specific exception codes (ILLEGAL DATA ADDRESS, SLAVE DEVICE FAILURE, etc.)
- **Configuration errors**: Reports invalid CSV format or missing fields
- **Conversion errors**: Flags unsupported or failed conversions per register
- **Connection timeouts**: Distinguishes between network and device issues

Errors are logged to: `logs/modbus_errors_YYYYMMDD_HHMMSS.log`

## Simulator

A Docker-based Modbus device simulator is included for testing without physical hardware:

- Template-driven register configuration
- Modbus exception responses (ILLEGAL_ADDRESS for undefined registers)
- REST API for runtime register value changes
- Defaults editor GUI for creating per-device initial values

See [simulator/SIMULATOR_GUIDE.md](simulator/SIMULATOR_GUIDE.md) for setup and usage.

### Quick Start

```bash
cd simulator
DEFAULTS_FILE=/app/defaults/ekip_defaults.json docker compose up -d --force-recreate
```

## Testing

```bash
# Run all tests
PYTHONPATH=src python -m unittest discover test -v

# Core tests only
PYTHONPATH=src python -m unittest test.test_pyModbusPollDevice -v

# GUI tests only
PYTHONPATH=src python -m unittest test.test_gui -v
```

The test suite covers:
- **Core (39 tests)**: Data conversion, register parsing, enum handling, offset logic, argument parsing, error scenarios
- **GUI (7 tests)**: Input validation, path abbreviation, header updates

## Project Structure

```
Modbus_Device_Scan/
├── src/modbus_device_scan/
│   ├── pyModbusPollDevice.py    # Main application (GUI + CLI)
│   ├── _conversion.py           # Data conversion methods
│   └── regList.csv              # Default register configuration
├── test/
│   ├── test_pyModbusPollDevice.py
│   └── test_gui.py
├── simulator/                   # Docker-based Modbus simulator
├── doc/                         # Documentation
├── requirements.txt
├── setup.cfg
├── pyproject.toml
└── README.md
```

## License

MIT License

## Support

For issues and feature requests, create an issue in the repository.
