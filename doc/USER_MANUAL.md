# Modbus Device Poller - User Manual

## Overview

The Modbus Device Poller is a Python-based **troubleshooting tool** for validating Modbus TCP device configurations. It is **not intended as a production monitoring tool** but rather as a validation and debugging utility for Modbus register configurations.

### Key Features

- **Configuration Validation**: Verify Modbus register mappings and conversion methods work correctly
- **CSV Configuration**: CSV-driven register configuration for any Modbus TCP device
- **Real-time Testing**: Single-shot or continuous polling modes for configuration validation
- **Data Conversion Testing**: Validates raw register values using configurable conversion methods
- **Advanced Error Detection**: Displays Modbus exception responses and communication errors
- **Fast Connection Testing**: Quick detection of network issues using ping tests (2 seconds vs 35+ seconds)
- **Flexible Addressing**: Supports individual registers, bit-level access, and multi-register values
- **Endianness Validation**: Tests big-endian and little-endian multi-register formats
- **Troubleshooting Information**: Displays raw values and errors for each read to aid in troubleshooting

### Primary Use Cases

- **Pre-deployment Validation**: Test Modbus configurations before deploying to production monitoring systems
- **Configuration Troubleshooting**: Debug register mappings, conversion methods, and data formats
- **Device Communication Testing**: Verify network connectivity and Modbus protocol communication
- **Data Format Verification**: Confirm register values convert correctly using specified methods

## Installation

### Prerequisites
- Python 3.8 or higher
- Network access to Modbus TCP devices

### Install Dependencies
```bash
pip install -r requirements.txt
```

This installs:
- **pymodbus** - Modbus TCP communication library
- **prettytable** - Formatted table output
- **pandas** - Data export functionality
- **numpy** - Numerical operations and data type conversions

### Verify Installation
```bash
python src/modbus_device_scan/pyModbusPollDevice.py --help
```

## Usage

### Quick Start
```bash
# Launch GUI (default behavior)
python src/modbus_device_scan/pyModbusPollDevice.py

# Launch GUI with pre-configured settings
python src/modbus_device_scan/pyModbusPollDevice.py -ip 192.168.1.100 -fp config.csv

# Command-line mode: Single poll
python src/modbus_device_scan/pyModbusPollDevice.py --no-gui -ip 192.168.1.100 -fp config.csv -pc False

# Command-line mode: Continuous polling
python src/modbus_device_scan/pyModbusPollDevice.py --no-gui -ip 192.168.1.100 -fp config.csv -pf 2.0
```

### Command Line Options

| Argument | Description | Default |
|----------|-------------|---------|
| `-ip`, `--ipaddress` | IP address of Modbus device | 172.20.178.235 |
| `-fp`, `--filepath` | Path to CSV configuration file | regList.csv |
| `-pf`, `--poll_frequency` | Poll frequency in seconds | 2.0 |
| `-pc`, `--poll_continuous` | Continuous polling mode (True/False) | True |
| `-gui`, `--gui_mode` | Launch graphical user interface | True |
| `--no-gui` | Disable GUI, use command-line mode | |
| `--logs` | Log management (purge/day/week/keep) | day |
| `--offset` | Register offset adjustment (None/-1/+1) | None |
| `--device` | Modbus device/slave ID (1-247) | 1 |

### Common Use Cases

**Configuration Validation:**
```bash
python src/modbus_device_scan/pyModbusPollDevice.py --no-gui -ip 192.168.1.100 -fp config.csv -pc False
```

**Troubleshooting Register Issues:**
```bash
python src/modbus_device_scan/pyModbusPollDevice.py --no-gui -ip 192.168.1.100 -fp troubleshoot.csv -pf 1.0
```

**Testing Address Offsets:**
```bash
python src/modbus_device_scan/pyModbusPollDevice.py --no-gui -ip 192.168.1.100 -fp test.csv --offset -1 -pc False
```

## Graphical User Interface

### Overview

The GUI mode is the default interface and provides an intuitive experience for device polling. It launches automatically unless `--no-gui` is specified.

### GUI Features

- **File Browser**: Select CSV configuration files with abbreviated path display
- **Connection Settings**: IP address, port (default: 502), device ID (1-247), register offset
- **Input Validation**: Real-time validation of all connection parameters
- **Single Poll Mode**: Click "Poll Device" button for one-time polling
- **Template Preview**: Loads register list from CSV before polling
- **Status Display**: Real-time connection status and error messages
- **Export**: CSV and Excel export of poll results
- **Settings Menu**: Log management and register offset configuration

### GUI Validation

- **IP Address**: Validates IPv4 format (e.g., 192.168.1.100)
- **Port Range**: 1-65535 (default: 502)
- **Device ID**: 1-247 (default: 1)
- **File Path**: Shows abbreviated paths for readability

## Configuration Files

### CSV Format

CSV files define the register configuration for polling:

#### Column Names

| Column | Description | Required |
|--------|-------------|----------|
| Associated Register Order | Register address(es) to read | Yes |
| Standard Attribute Name | Descriptive name for the data point | Yes |
| Vendor Attribute Name | Additional description or vendor-specific name | No |
| Conversion Method | How to interpret the raw register data | Yes |
| Modbus Function Code | Modbus function code (1-4) | Yes |
| Units | Engineering units (V, A, kW, etc.) | No |
| Enum | Enumeration mapping for discrete values | No |

Alternative user-friendly column names are also supported:

| Standard Name | User-Friendly Name |
|---------------|-------------------|
| Associated Register Order | registers |
| Standard Attribute Name | name |
| Vendor Attribute Name | description |
| Conversion Method | conversion |
| Modbus Function Code | FC |
| Units | units |
| Enum | enum |

#### Modbus Function Codes

| Code | Register Type | Description |
|------|---------------|-------------|
| 1 | Coil | Read/Write single bit outputs |
| 2 | Discrete Input | Read-only single bit inputs |
| 3 | Holding Register | Read/Write 16-bit registers (most common) |
| 4 | Input Register | Read-only 16-bit registers |

#### Register Address Format

##### Modbus Address Convention
Many device manuals use a 5 or 6-digit addressing scheme where the first digit indicates the function code:

| Address Range | Function Code | Example Doc Address | Actual Register |
|---------------|---------------|-------------------|-----------------|
| 00001-09999 | 1 (Coil) | 00001 | 1 |
| 10001-19999 | 2 (Discrete) | 10001 | 1 |
| 30001-39999 | 4 (Input) | 30001 | 1 |
| 40001-49999 | 3 (Holding) | 40001 | 1 |

**Example:**
- Documentation shows: `40001`
- Register number to use: `1`
- Function code to use: `3`

##### Register Formats

**Single Register:**
```
100
```

**Multiple Registers (comma-delimited, use quotes in CSV):**
```
"100,101,102"
```

**Bit Access:**
```
100.1    # Register 100, bit 1 (LSB)
100.16   # Register 100, bit 16 (MSB)
```

**Auto-expansion for multi-register conversions:**

When you specify a single register address with a multi-register conversion method, the tool automatically reads consecutive registers starting from that address:

```csv
100,Power,PWR,float,3,kW,
```

This reads registers 100 and 101 (2 registers for 32-bit float), assuming **big-endian word order** (register 100 = most significant word, register 101 = least significant word).

Auto-expansion register counts:
- `float` / `float32` / `uint_32` / `int_32`: 2 registers
- `double` / `uint_64` / `int_64`: 4 registers
- `ascii_janitza_device_time`: 6 registers
- `ascii_flores_vfi_event_timestamp`: 12 registers

##### Endianness (Word Order)

Modbus devices store multi-register values in different word orders. The tool processes registers **in the order you list them** — the first register listed becomes the most significant word.

**Big-Endian / Word Order AB (most common):**

Most Modbus devices use big-endian word order where the higher register address holds the least significant word:

```csv
"100,101",Power,PWR,float,3,kW,
```
Register 100 = MSW (most significant word), Register 101 = LSW (least significant word)

This is equivalent to auto-expansion: just writing `100` with `float` gives the same result.

**Little-Endian / Word Order BA (word-swapped):**

Some devices (e.g., certain Schneider, Wago, or older PLCs) store the least significant word in the lower register:

```csv
"101,100",Power,PWR,float,3,kW,
```
Register 101 is read first (becomes MSW for conversion), Register 100 is read second (becomes LSW).

By reversing the register order in your CSV, you effectively word-swap the value before conversion.

**How to determine your device's word order:**

1. Read a known value (e.g., a voltage you can verify with a meter)
2. Try big-endian first: `"100,101"` with `float`
3. If the value looks wrong (very large, very small, or NaN), try little-endian: `"101,100"` with `float`
4. Check the device manual — look for terms like "word order", "byte order", "high word first", or "low word first"

**Important notes:**
- Auto-expansion (single register address) always assumes big-endian
- For little-endian devices, you must explicitly list registers in reversed order
- Byte order *within* a register (16-bit) is always big-endian per the Modbus specification — only the *word order* across registers varies
- The `*_mod10_reverse` methods handle reversed word order for modulus-10 conversions specifically

**Examples showing both word orders:**

```csv
Associated Register Order,Standard Attribute Name,Vendor Attribute Name,Conversion Method,Modbus Function Code,Units,Enum
"100,101",Power (Big-Endian),PWR_BE,float,3,kW,
"101,100",Power (Little-Endian),PWR_LE,float,3,kW,
"200,201",Energy (Big-Endian),E_BE,uint_32,3,kWh,
"201,200",Energy (Little-Endian),E_LE,uint_32,3,kWh,
```

#### Example CSV File

```csv
Associated Register Order,Standard Attribute Name,Vendor Attribute Name,Conversion Method,Modbus Function Code,Units,Enum
100,Voltage L1,V_L1_N,uint_16,3,V,
102,Current L1,I_L1,uint_16,3,A,
"200,201",Power Total,P_TOTAL,float,3,kW,
300,Device Status,STATUS,uint_16,3,,1_OK_0_FAULT
300.1,Alarm State,ALARM,is_bit_set,3,,1_ALARM_0_NORMAL
"400,401",Energy Total,E_TOTAL,uint_32,3,kWh,
```

#### Conversion Methods

**Standard Types:**
- `uint_16` / `int_16`: 16-bit unsigned/signed integer
- `uint_32` / `int_32`: 32-bit unsigned/signed integer (2 registers)
- `uint_64` / `int_64`: 64-bit unsigned/signed integer (4 registers)
- `uint_8` / `int_8`: 8-bit unsigned/signed integer
- `float`: 32-bit IEEE 754 floating point (2 registers)
- `double`: 64-bit IEEE 754 double precision (4 registers)
- `bool`: Boolean (1 = True, 0 = False)
- `uint_16_invert`: Inverted binary logic (0→1, 1→0)
- `bitmap`: Display register as bitmap
- `hex_no_prefix`: Hex display without 0x prefix

**ASCII and String:**
- `ascii`: Single/multi-register ASCII string
- `ascii_multi`: Multi-register ASCII text concatenation

**Bit Operations:**
- `is_bit_set`: Extract specific bit from register
- `is_bit_set_invert`: Extract and invert specific bit

**Device-Specific:**
- `abb_ekip_dynamic_conversion`: ABB Ekip dynamic parameter
- `abb_ekip_l_curve_type`: ABB Ekip L-curve type
- `abb_ekip_last_trip_cause`: ABB Ekip trip cause
- `ekip_baud_rate` / `ekip_cb_poles` / `ekip_sw_version`: ABB Ekip parameters
- `eaton_date` / `eaton_energy` / `eaton_net_energy`: Eaton meter conversions
- `eaton_pxm4k_pxm6k_date`: Eaton PXM date format
- `schneider_date_time`: Schneider Electric datetime
- `kohler_date` / `kohler_time`: Kohler generator date/time
- `cummins_generator_op_state`: Cummins generator state
- `micrologic_i2t_enable_flag` / `micrologic_protection_enable_flag`: Schneider Micrologic

**Timestamp Conversions:**
- `ascii_janitza_device_time`: Janitza meter timestamp (6 registers)
- `ascii_flores_vfi_event_timestamp`: Flores VFI timestamp (12 registers)
- `ascii_generic_device_time`: Generic device time (6 registers)
- `uint32_epoch_seconds_to_datetime`: Epoch seconds to datetime
- `convert_six_register_date`: Six-register date format

**Multi-Register Math:**
- `2_reg_mod10` / `3_reg_mod10` / `4_reg_mod10`: Modulus-10 precision
- `2_reg_mod10_reverse` / `3_reg_mod10_reverse` / `4_reg_mod10_reverse`: Reverse byte order

**Other:**
- `4q_fp_pf`: Four-quadrant power factor
- `trendpoint_ip`: IP address conversion
- `checksum_24`: 24-bit checksum

#### Enumeration Format

Map numeric values to descriptive text using underscore-separated pairs:
```
1_on_0_off          → 1="on", 0="off"
0_closed_1_open     → 0="closed", 1="open"
1_OK_2_WARNING_3_FAULT  → 1="OK", 2="WARNING", 3="FAULT"
```

## Output

### Output Columns

| Column | Description |
|--------|-------------|
| Name | Descriptive name for the data point |
| Description | Vendor-specific attribute name |
| Type | Register type (Holding Register, Input Register, etc.) |
| Address | Register address (with bit number if applicable) |
| Value | Converted value (with enum mapping if configured) |
| Conversion Method | Method used to convert raw data |
| MB Function # | Modbus function code |
| ENG unit | Engineering units |
| Raw Values | Raw register values in hexadecimal |

### Error Handling

The tool provides comprehensive error detection and reporting:

- **Fast Network Detection**: Issues detected via ping in ~2 seconds
- **Modbus Exception Codes**:
  - `ILLEGAL FUNCTION` (Code 1)
  - `ILLEGAL DATA ADDRESS` (Code 2)
  - `ILLEGAL DATA VALUE` (Code 3)
  - `SLAVE DEVICE FAILURE` (Code 4)
  - `ACKNOWLEDGE` (Code 5)
  - `SLAVE DEVICE BUSY` (Code 6)
  - `MEMORY PARITY ERROR` (Code 8)
  - `GATEWAY PATH UNAVAILABLE` (Code 10)
  - `GATEWAY TARGET DEVICE FAILED TO RESPOND` (Code 11)
- **COMMUNICATION ERROR**: Network timeout or connection issues
- **CONVERSION_ERROR**: Issues with data conversion methods

### Connection Status Messages

- **Normal**: `Last updated: 2025-11-17 12:20:15`
- **Partial**: `PARTIAL CONNECTION: 5/35 registers failed`
- **Lost**: `CONNECTION LOST: All registers failed`

## Troubleshooting

### Connection Issues

**"Cannot connect to Modbus device"**
- Verify device IP address and network connectivity
- Check if device is powered on and responding to ping
- Ensure Modbus TCP port 502 is open
- Verify device ID/address (default: 1)

**"CONNECTION LOST" during polling**
- Check network stability
- Verify device isn't overloaded with requests
- Reduce polling frequency with `-pf` parameter

### Configuration Issues

**"ILLEGAL DATA ADDRESS" errors**
- Verify register addresses match device documentation
- Check if leading digit needs to be removed (40001 → 1)
- Ensure function code matches register type
- Try `--offset -1` or `--offset +1`

**Incorrect values or scaling**
- If a float reads as a very large number, very small number, or `NaN`, the word order is likely wrong — try reversing the register order (e.g., `"101,100"` instead of `"100,101"`)
- If a uint_32/int_32 value is wildly off, the words may be swapped — reverse register order
- Check conversion method matches data type
- Compare raw values with expected hex values (the Raw Values column shows exactly what was read)
- For scaled values (e.g., device reports in tenths), the tool does not auto-scale — the displayed value is the raw converted value

**CSV parsing errors with multi-register entries**
- Use double quotes around comma-separated registers: `"100,101"`
- Verify CSV column headers match expected names

### Performance Issues

**Slow polling or timeouts**
- Reduce number of registers in configuration
- Increase polling frequency (`-pf` parameter)
- Check network latency to device
- Use consecutive register addresses when possible

## Tips

1. **Register Addressing**: Always verify addresses match device documentation
2. **Endianness**: Auto-expansion assumes big-endian (MSW first). If values look wrong for float/uint_32/int_32, explicitly list registers in reverse order: `"101,100"` instead of relying on auto-expansion from `100`
3. **Bit Numbering**: Bit 1 = LSB, Bit 16 = MSB for 16-bit registers
4. **Function Codes**: Use FC 3 (Holding) or FC 4 (Input) for most numeric data
5. **Testing**: Start with single registers before complex multi-register configurations
6. **Error Analysis**: Check raw values column for detailed error messages
7. **Address Offsets**: Use `--offset` if device addressing is off by one
8. **Log Management**: Use `--logs` parameter to manage disk space
