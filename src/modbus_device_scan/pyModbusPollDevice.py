from pymodbus.client import ModbusTcpClient
from prettytable import PrettyTable
import struct
import time
import os
import csv
import logging
import argparse
import pandas as pd
try:
    from ._conversion import convert_hex_value, ConversionMethodNotFoundException, convert_registers_to_value, fallback_conversion
except ImportError:
    from _conversion import convert_hex_value, ConversionMethodNotFoundException, convert_registers_to_value, fallback_conversion
import socket
import subprocess
import platform
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple, List, Union, Dict, Any


def clear_screen():
    """Clear the terminal screen using subprocess for better security"""
    subprocess.run(['cls' if os.name == 'nt' else 'clear'], shell=True, check=False)


# Use pathlib and proper singleton pattern for logging
class LoggingManager:
    _instance = None
    _logger = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    @classmethod
    def reset_instance(cls):
        """Reset singleton instance for testing"""
        cls._instance = None
        if hasattr(cls, '_logger'):
            cls._logger = None
    
    def get_logger(self):
        if self._logger is None:
            self._setup_logging()
        return self._logger
    
    def _setup_logging(self):
        logs_dir = "logs"
        if not os.path.exists(logs_dir):
            os.makedirs(logs_dir)
        
        log_filename = os.path.join(logs_dir, f"modbus_errors_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[logging.FileHandler(log_filename)]
        )
        
        logging.getLogger('pymodbus').setLevel(logging.WARNING)
        self._logger = logging.getLogger(__name__)


def setup_logging():
    """Get logger instance"""
    return LoggingManager().get_logger()

# Use dataclass for better structure
from dataclasses import dataclass

@dataclass
class ModbusConfig:
    """Configuration for Modbus operations"""
    host: str = "192.168.127.101"
    timeout: int = 1
    port: int = 502

# Use enum for function codes
from enum import IntEnum

class ModbusFunctionCode(IntEnum):
    READ_COILS = 1
    READ_DISCRETE_INPUTS = 2
    READ_HOLDING_REGISTERS = 3
    READ_INPUT_REGISTERS = 4

# Standard Modbus exception code messages - use dict comprehension
MODBUS_EXCEPTIONS = {
    code: desc for code, desc in [
        (1, "ILLEGAL FUNCTION"), (2, "ILLEGAL DATA ADDRESS"), (3, "ILLEGAL DATA VALUE"),
        (4, "SLAVE DEVICE FAILURE"), (5, "ACKNOWLEDGE"), (6, "SLAVE DEVICE BUSY"),
        (8, "MEMORY PARITY ERROR"), (10, "GATEWAY PATH UNAVAILABLE"),
        (11, "GATEWAY TARGET DEVICE FAILED TO RESPOND")
    ]
}

def create_modbus_connection(host: str = "192.168.127.101", port: int = 502) -> Tuple[Optional[ModbusTcpClient], Optional[str]]:
    """Create Modbus TCP connection with network connectivity test"""
    try:
        if not _test_network_connectivity(host):
            error_msg = f"Ping failed to {host} - Host unreachable"
            setup_logging().error(error_msg)
            return None, error_msg
            
        client = ModbusTcpClient(host, port=port, timeout=1)
        if client.connect():
            setup_logging().info(f"Successfully connected to Modbus device at {host}")
            return client, None
        else:
            error_msg = f"Modbus connection failed to {host} - Device not responding on port {port}"
            setup_logging().error(error_msg)
            return None, error_msg
            
    except Exception as e:
        error_msg = f"Connection error for {host}: {str(e)}"
        setup_logging().error(error_msg)
        return None, error_msg

def _test_network_connectivity(host: str) -> bool:
    """Test network connectivity using ping"""
    try:
        param = "-n" if platform.system().lower() == "windows" else "-c"
        result = subprocess.run(
            ["ping", param, "1", host], 
            capture_output=True, 
            text=True, 
            timeout=5,
            check=False
        )
        return result.returncode == 0
    except (subprocess.TimeoutExpired, subprocess.SubprocessError):
        return False

def read_modbus_registers(client: Optional[ModbusTcpClient], address: int, reg_count: int, 
                         function_code: int, device: int = 1) -> Union[List[int], Tuple[List[int], str]]:
    """Read Modbus registers with error handling"""
    if client is None:
        return [4], "CLIENT CONNECTION FAILED"
    
    # Use mapping instead of match for better compatibility
    function_map = {
        ModbusFunctionCode.READ_COILS: client.read_coils,
        ModbusFunctionCode.READ_DISCRETE_INPUTS: client.read_discrete_inputs,
        ModbusFunctionCode.READ_HOLDING_REGISTERS: client.read_holding_registers,
        ModbusFunctionCode.READ_INPUT_REGISTERS: client.read_input_registers,
    }
    
    try:
        read_func = function_map.get(function_code, client.read_input_registers)
        result = read_func(address=address, count=reg_count, device_id=device)

        if hasattr(result, 'isError') and result.isError():
            return _handle_modbus_read_error(result, function_code, address, reg_count, device)
        
        return _extract_register_values(result)
        
    except Exception as e:
        setup_logging().error(f"Error reading address {address}: {str(e)}")
        return [255], f"COMMUNICATION ERROR: {str(e)}"

def _handle_modbus_read_error(result, function_code: int, address: int, reg_count: int, device: int):
    """Handle Modbus read errors"""
    exception_code = getattr(result, 'exception_code', 1)
    error_message = MODBUS_EXCEPTIONS.get(exception_code, f"UNKNOWN EXCEPTION CODE {exception_code}")
    
    function_names = {
        1: "read_coils", 2: "read_discrete_inputs", 
        3: "read_holding_registers", 4: "read_input_registers"
    }
    pymodbus_function = function_names.get(function_code, "read_input_registers")
    
    setup_logging().error(
        f"pyModbus error - Function:{pymodbus_function}, Address:{address}, "
        f"Count:{reg_count}, Device_ID:{device}, Exception:{hex(exception_code)} - {error_message}"
    )
    
    return ["ExceptResponce: " + hex(exception_code)], error_message

def _extract_register_values(result) -> List[int]:
    """Extract values from Modbus result"""
    if hasattr(result, 'registers'):
        return list(result.registers)
    elif hasattr(result, 'bits'):
        return [1 if x else 0 for x in result.bits]
    else:
        return [3], "SLAVE DEVICE FAILURE"

def apply_register_offset(register_addresses, offset):
    """Apply offset to register addresses based on offset parameter"""
    if offset is None:
        return register_addresses
    
    offset_value = int(offset)
    return [max(0, addr + offset_value) for addr in register_addresses]

def parse_register_addresses(register_order_str, conversion_method=''):
    """Parse register addresses from string"""
    register_order_str = str(register_order_str).strip()
    
    # Handle comma-separated multiple registers
    if ',' in register_order_str:
        addresses = [int(addr.strip()) for addr in register_order_str.split(',')]
        return addresses, len(addresses), None, register_order_str
    
    # Handle bit notation (register.bit)
    if '.' in register_order_str:
        register_address, bit_number_str = register_order_str.split('.')
        return [int(register_address)], 1, int(bit_number_str) - 1, register_order_str
    
    # Handle single register with conversion-specific expansion
    base_address = int(register_order_str)
    
    # Define register count mapping for multi-register conversions
    multi_register_counts = {
        'int_32': 2,
        'int32': 2,
        'uint_32': 2,
        'float': 2,
        'float32': 2,
        'double': 2,
        '2_reg_sint': 2,
        'int_64': 4,
        'uint_64': 4,
        'ascii_flores_vfi_event_timestamp': 12,
        'ascii_janitza_device_time': 6
    }
    
    register_count = multi_register_counts.get(conversion_method, 1)
    
    if register_count == 1:
        return [base_address], 1, None, register_order_str
    else:
        addresses = list(range(base_address, base_address + register_count))
        return addresses, register_count, None, register_order_str

def create_enum_dict(enum_string):
    """Create dictionary from enum patterns like '1_true_0_false' or '1_plc_failed_0_normal'"""
    try:
        parts = enum_string.split('_')
        if len(parts) >= 4:
            # Find the positions of numeric parts
            enum_dict = {}
            i = 0
            while i < len(parts):
                if parts[i].isdigit():
                    key = int(parts[i])
                    # Collect value parts until next digit or end
                    value_parts = []
                    i += 1
                    while i < len(parts) and not parts[i].isdigit():
                        value_parts.append(parts[i])
                        i += 1
                    if value_parts:
                        enum_dict[key] = ' '.join(value_parts).lower()
                else:
                    i += 1
            return enum_dict
        return {}
    except Exception:
        return {}

def mask_to_bit_number(mask_str):
    """Convert hex mask to bit number (1-based)"""
    try:
        mask_value = int(mask_str, 16)
        bit_position = 0
        while mask_value > 1:
            mask_value >>= 1
            bit_position += 1
        return bit_position + 1
    except:
        return 1


def normalize_column_names(data):
    """Normalize column names to standard format"""
    column_mapping = {
        'name': 'Standard Attribute Name',
        'description': 'Vendor Attribute Name', 
        'conversion': 'Conversion Method',
        'units': 'Units',
        'registers': 'Associated Register Order',
        'FC': 'Modbus Function Code',
        'enum': 'Enum'
    }
    
    normalized_data = []
    for row in data:
        normalized_row = {}
        for key, value in row.items():
            # Use mapping if exists, otherwise keep original key
            standard_key = column_mapping.get(key, key)
            normalized_row[standard_key] = value
        normalized_data.append(normalized_row)
    
    return normalized_data

def read_config_file(filename):
    """Read configuration from CSV file"""
    file_ext = os.path.splitext(filename)[1].lower()
    
    if file_ext != '.csv':
        raise ValueError(f"Unsupported file format: {file_ext}. Only CSV files are supported.")
    
    try:
        with open(filename, mode='r') as csv_file:
            data = list(csv.DictReader(csv_file))
        
        return normalize_column_names(data)
        
    except Exception as e:
        setup_logging().error(f"Error reading config file {filename}: {str(e)}")
        raise

def format_enum_value(value: Any, enum_value: Optional[str], json_enums: Dict[str, Any] = None) -> str:
    """Format value using enum definitions"""
    if not (enum_value and pd.notna(enum_value) and str(enum_value).strip()):
        return str(value)
    
    enum_dict = create_enum_dict(str(enum_value))
    return enum_dict.get(value, f"UNKNOWN({value})")

def get_register_type(function_code: Union[str, int]) -> str:
    """Get register type description from Modbus function code"""
    type_map = {
        1: "Coil", 2: "Discrete Input", 
        3: "Holding Register", 4: "Input Register"
    }
    return type_map.get(int(function_code), "Unknown")

def apply_register_offset(register_addresses: List[int], offset: Union[str, int, None]) -> List[int]:
    """Apply register offset if specified with clamping to prevent negative addresses"""
    if not offset:
        return register_addresses
    
    # Handle both string and integer offsets
    if isinstance(offset, str):
        offset_map = {'-1': -1, '+1': 1}
        offset_value = offset_map.get(offset, 0)
    else:
        offset_value = int(offset)
    
    return [max(0, addr + offset_value) for addr in register_addresses]

def process_register_row(client, rList, register_sequences, offset=None, device=1):
    """Process a single register configuration row"""
    
    # Parse register configuration
    register_config = _parse_register_config(rList, register_sequences)
    register_addresses = apply_register_offset(register_config['addresses'], offset)
    final_address_str = _format_address_string(register_addresses, register_config.get('bit_number_str'))
    
    # Read registers
    function_code = rList.get('Modbus Function Code', '3')
    result = _read_registers(client, register_addresses, register_config['count'], function_code, device)
    
    # Process result and format values
    format_values, raw_values = _process_register_result(
        result, register_config, rList.get('Conversion Method', ''), final_address_str, function_code
    )
    
    # Handle communication errors
    if format_values == "COMMUNICATION_ERROR":
        return _create_error_row(rList, final_address_str, function_code, "ERROR", raw_values)
    
    return _create_result_row(rList, final_address_str, function_code, format_values, raw_values)


def _parse_register_config(rList, register_sequences):
    """Parse register configuration from row data"""
    register_order = rList.get('Associated Register Order', '0')
    conversion_method = rList.get('Conversion Method', '')
    
    # Parse string format
    register_order_str = str(register_order)
    addresses, count, bit_number, _ = parse_register_addresses(register_order_str, conversion_method)
    
    return {
        'addresses': addresses,
        'count': count,
        'bit_number': bit_number,
        'bit_number_str': str(bit_number + 1) if bit_number is not None else None
    }


def _format_address_string(register_addresses, bit_number_str):
    """Format address string for display"""
    if bit_number_str is not None:
        return f"{register_addresses[0]}.{bit_number_str}"
    elif len(register_addresses) > 1:
        return ','.join(map(str, register_addresses))
    else:
        return str(register_addresses[0])


def _read_registers(client, register_addresses, reg_count, function_code, device):
    """Read registers handling both single and multiple addresses"""
    if len(register_addresses) == 1:
        return read_modbus_registers(client, register_addresses[0], reg_count, int(function_code), device)
    
    # Handle non-consecutive addresses
    regs, error_message = [], None
    for addr in register_addresses:
        single_result = read_modbus_registers(client, addr, 1, int(function_code), device)
        if isinstance(single_result, tuple):
            single_regs, single_error = single_result
            regs.extend(single_regs)
            error_message = error_message or single_error
        else:
            regs.extend(single_result)
    
    return (regs, error_message) if error_message else regs


def _process_register_result(result, register_config, conversion_method, final_address_str, function_code):
    """Process register read result and format values"""
    
    # Handle communication errors
    if isinstance(result, tuple):
        regs, error_message = result
        if error_message and "COMMUNICATION ERROR" in error_message:
            return "COMMUNICATION_ERROR", error_message
        return _handle_modbus_error(regs, error_message)
    
    regs = result
    
    # Check for Modbus exceptions
    if any(isinstance(reg, str) and reg.startswith("ExceptResponce:") for reg in regs):
        return _handle_modbus_exception(regs, conversion_method, final_address_str, function_code)
    
    # Process bit operations
    if register_config.get('bit_number') is not None:
        return _process_bit_value(regs, register_config, conversion_method)
    
    # Process register values
    return _process_register_value(regs, conversion_method)


def _handle_modbus_error(regs, error_message):
    """Handle Modbus communication errors"""
    if regs and isinstance(regs[0], str) and regs[0].startswith("ExceptResponce:"):
        exception_code_str = regs[0].split(": ")[1] if ":" in regs[0] else "0x1"
        return "MODBUS_ERROR", f"{exception_code_str} - {error_message}"
    return "ERROR", error_message


def _handle_modbus_exception(regs, conversion_method, final_address_str, function_code):
    """Handle Modbus exception responses"""
    exception_code_str = regs[0].split(": ")[1] if ":" in regs[0] else "0x1"
    exception_code = int(exception_code_str, 16)
    exception_desc = MODBUS_EXCEPTIONS.get(exception_code, f"UNKNOWN EXCEPTION CODE {exception_code}")
    
    setup_logging().error(f"Modbus error - Method:{conversion_method}, Addr:{final_address_str}, FC:{function_code}, Response:{regs}")
    return "MODBUS_ERROR", f"{exception_code_str} - {exception_desc}"


def _process_bit_value(regs, register_config, conversion_method):
    """Process bit-level register values"""
    raw_register_value = regs[0] if regs else 0
    bit_number = register_config['bit_number']
    bit_mask = 1 << bit_number
    original_bit_value = 1 if (raw_register_value & bit_mask) else 0
    
    bit_value = (1 - original_bit_value) if conversion_method == 'is_bit_set_invert' else original_bit_value
    
    return bit_value, f"Reg:0x{raw_register_value:04X} Bit{register_config['bit_number_str']}:{original_bit_value}"


def _process_register_value(regs, conversion_method):
    """Process standard register values"""
    converted_value = convert_registers_to_value(regs, conversion_method)
    
    # Format float values
    if conversion_method == 'float' and isinstance(converted_value, (float, int)):
        converted_value = f"{float(converted_value):.2f}"
    
    # Handle raw values formatting
    if len(regs) > 1:
        raw_values = f"Regs:{[hex(r) for r in regs]}"
        if conversion_method == 'abb_ekip_last_trip_cause':
            raw_values += f" trip:{converted_value}"
    else:
        raw_values = regs
    
    return converted_value, raw_values


def _create_error_row(rList, final_address_str, function_code, format_values, raw_values):
    """Create error result row"""
    return _create_result_row(rList, final_address_str, function_code, format_values, raw_values)


def _create_result_row(rList: Dict[str, Any], final_address_str: str, function_code: str, 
                      format_values: Any, raw_values: Any) -> List[str]:
    """Create result row with common formatting and safer field access"""
    
    # Apply enum formatting for non-ABB Ekip methods (except trip cause)
    conversion_method = rList.get('Conversion Method', '')
    if not (conversion_method.startswith('abb_ekip_') and conversion_method != 'abb_ekip_last_trip_cause'):
        format_values = format_enum_value(format_values, rList.get('Enum'))
    
    return [
        rList.get('Standard Attribute Name', ''),
        _safe_get_field(rList, 'Vendor Attribute Name'),
        get_register_type(function_code),
        final_address_str,
        format_values,
        conversion_method,
        function_code,
        _safe_get_field(rList, 'Units'),
        raw_values
    ]

def _safe_get_field(row_data: Dict[str, Any], field: str, default: str = '') -> str:
    """Safely get field value with pandas null check"""
    value = row_data.get(field, default)
    return value if pd.notna(value) else default

def test_modbus_connection(client, device=1):
    """Quick test to check if Modbus connection is still active"""
    if client is None:
        return False
    try:
        # Try reading register 22 (from your config) - any response means connection is working
        result = client.read_holding_registers(22, 1, slave=device)
        return result is not None
    except:
        return False

def test_host_connectivity(host):
    """Quick ping test to check if host is reachable"""
    try:
        if platform.system().lower() == "windows":
            # Windows: ping -n 1 -w 3000 (3 second timeout in milliseconds)
            result = subprocess.run(["ping", "-n", "1", "-w", "3000", host], 
                                  capture_output=True, text=True, timeout=5)
        else:
            # Unix/Linux/Mac: ping -c 1 -W 3 (3 second timeout)
            result = subprocess.run(["ping", "-c", "1", "-W", "3", host], 
                                  capture_output=True, text=True, timeout=5)
        return result.returncode == 0
    except:
        return False

def create_output_table(csv_filename="regList.csv", host="172.20.178.235", offset=None, device=1, client=None, port=502):
    """Create formatted output table from configuration data"""
    # CSV headers
    name_header = "Name"
    description_header = "Description"
    
    # Use provided client or create new one
    if client is None:
        client, error_msg = create_modbus_connection(host, port)
        if client is None:
            return error_msg
        close_client = True
    else:
        close_client = False

    # Quick ping test before processing all registers
    if not test_host_connectivity(host):
        setup_logging().warning("Ping test failed - marking all registers as communication errors")
        # Return a table with all registers marked as communication errors
        table = PrettyTable()
        table.field_names = [name_header, description_header, "Type", "Address", "Value", 
                            "Conversion Method", "MB Function #", "ENG unit", "raw Values"]
        
        try:
            config_data = read_config_file(csv_filename)
            total_registers = len(config_data)
            
            for rList in config_data:
                register_order = rList.get('Associated Register Order', '0')
                function_code = rList.get('Modbus Function Code', '3')
                
                table.add_row([
                    rList.get('Standard Attribute Name', ''),
                    rList.get('Vendor Attribute Name', '') if pd.notna(rList.get('Vendor Attribute Name', '')) else '',
                    get_register_type(function_code),
                    str(register_order),
                    'ERROR',
                    rList.get('Conversion Method', ''),
                    function_code,
                    rList.get('Units', '') if pd.notna(rList.get('Units', '')) else '',
                    'COMMUNICATION ERROR: Host unreachable'
                ])
            
            # Mark all registers as failed
            table.communication_errors = total_registers
            table.total_registers = total_registers
            
        except Exception as e:
            setup_logging().error(f"Error reading config file during ping failure: {e}")
        
        if close_client and client:
            client.close()
        
        return table

    table = PrettyTable()
    table.field_names = [name_header, description_header, "Type", "Address", "Value", 
                        "Conversion Method", "MB Function #", "ENG unit", "raw Values"]

    communication_errors = 0
    total_registers = 0
    
    try:
        config_data = read_config_file(csv_filename)
        register_sequences = {}
        
        for rList in config_data:
            total_registers += 1
            try:
                row = process_register_row(client, rList, register_sequences, offset, device)
                table.add_row(row)
                # Check if this row has a communication error
                if row[4] == "ERROR" and "COMMUNICATION ERROR" in str(row[8]):
                    communication_errors += 1
            except Exception as e:
                communication_errors += 1
                setup_logging().error(f"Error processing row: {rList.get('Standard Attribute Name', 'unknown')}: {str(e)}")
                table.add_row([
                    rList.get('Standard Attribute Name', 'ERROR'),
                    rList.get('Vendor Attribute Name', '') if pd.notna(rList.get('Vendor Attribute Name', '')) else '',
                    get_register_type(rList.get('Modbus Function Code', '3')),
                    str(rList.get('Associated Register Order', '0')),
                    'ERROR', rList.get('Conversion Method', ''),
                    rList.get('Modbus Function Code', ''),
                    rList.get('Units', '') if pd.notna(rList.get('Units', '')) else '',
                    'PROCESSING ERROR'
                ])
    finally:
        if client and close_client:
            client.close()
            setup_logging().info("Modbus connection closed")
    
    # Store communication status for polling display
    table.communication_errors = communication_errors
    table.total_registers = total_registers
    
    return table

def get_connection_status_message(table):
    """Generate connection status message based on communication errors"""
    if hasattr(table, 'communication_errors') and hasattr(table, 'total_registers'):
        if table.communication_errors == 0:
            return f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        elif table.communication_errors == table.total_registers:
            return f"CONNECTION LOST: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} - All registers failed"
        else:
            return f"PARTIAL CONNECTION: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} - {table.communication_errors}/{table.total_registers} registers failed"
    else:
        return f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"

def parse_arguments():
    """Parse command line arguments"""
    import sys
    
    parser = argparse.ArgumentParser(
        description='Modbus device polling from configuration file',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Examples:
  %(prog)s -ip 192.168.1.100 -fp config.csv -pc False
  %(prog)s -ip 192.168.1.100 -fp config.csv -pf 1.0
  %(prog)s -ip 192.168.1.100 -fp config.csv --logs keep
  %(prog)s --gui -ip 192.168.1.100 -fp config.csv
        ''')
    
    parser.add_argument('-ip', '--ipaddress', default='172.20.178.235', 
                       help='IP address of Modbus device (default: %(default)s)')
    parser.add_argument('-fp', '--filepath', default=None,
                       help='Path to configuration file (CSV)')
    parser.add_argument('-pf', '--poll_frequency', type=float, default=2.0,
                       help='Poll frequency in seconds (default: %(default)s)')
    parser.add_argument('-pc', '--poll_continuous', type=lambda x: x.lower() == 'true', 
                       default=True, metavar='True/False',
                       help='Continuous polling mode (default: %(default)s)')
    parser.add_argument('-gui', '--gui_mode', action='store_true', default=True,
                       help='Launch GUI interface (default: %(default)s)')
    parser.add_argument('--no-gui', dest='gui_mode', action='store_false',
                       help='Disable GUI and use command-line mode')
    parser.add_argument('--logs', choices=['purge', 'day', 'week', 'keep'], default='day',
                       help='''Log file management (default: %(default)s):
  purge = delete all logs
  day   = keep logs for 1 day
  week  = keep logs for 1 week  
  keep  = keep all logs''')
    parser.add_argument('--offset', choices=[None, '-1', '+1'], default=None,
                       help='''Register offset adjustment (default: %(default)s):
  None = no address change
  -1   = subtract 1 from addresses
  +1   = add 1 to addresses''')
    parser.add_argument('--device', type=int, default=1,
                       help='Modbus device/slave ID (default: %(default)s)')
    
    return parser.parse_args()

def manage_log_files(logs_action):
    """Manage log files based on specified action"""
    import os
    import glob
    from datetime import datetime, timedelta
    
    logs_dir = "logs"
    if not os.path.exists(logs_dir):
        return  # No logs directory, nothing to manage
    
    if logs_action == 'purge':
        # Delete all log files
        log_files = glob.glob(os.path.join(logs_dir, "*.log"))
        for log_file in log_files:
            try:
                os.remove(log_file)
                print(f"Deleted: {log_file}")
            except Exception as e:
                print(f"Error deleting {log_file}: {e}")
        print(f"Purged {len(log_files)} log files")
        
    elif logs_action in ['day', 'week']:
        # Keep logs for specified time period
        cutoff_days = 1 if logs_action == 'day' else 7
        cutoff_time = datetime.now() - timedelta(days=cutoff_days)
        
        log_files = glob.glob(os.path.join(logs_dir, "*.log"))
        deleted_count = 0
        
        for log_file in log_files:
            try:
                file_time = datetime.fromtimestamp(os.path.getmtime(log_file))
                if file_time < cutoff_time:
                    os.remove(log_file)
                    print(f"Deleted old log: {log_file}")
                    deleted_count += 1
            except Exception as e:
                print(f"Error processing {log_file}: {e}")
        
        print(f"Deleted {deleted_count} log files older than {cutoff_days} day(s)")
    
    # 'keep' action does nothing - just keep all logs

def run_polling(args):
    """Run polling operation"""
    manage_log_files(args.logs)
    setup_logging().info(f"Starting Modbus polling - IP: {args.ipaddress}, File: {args.filepath}")
    
    polling_strategy = _get_polling_strategy(args.poll_continuous)
    polling_strategy(args)


def _get_polling_strategy(is_continuous):
    """Get appropriate polling strategy based on mode"""
    return _run_continuous_polling if is_continuous else _run_single_poll


def _run_single_poll(args):
    """Execute single polling operation"""
    table = create_output_table(args.filepath, args.ipaddress, args.offset, args.device)
    
    if isinstance(table, str):
        print(f"Cannot create table: {table}")
        exit(1)
    
    _display_single_poll_result(table, args)


def _run_continuous_polling(args):
    """Execute continuous polling operation"""
    print(f"Starting continuous polling every {args.poll_frequency} seconds...")
    print("Press Ctrl+C to stop polling")
    
    client = _initialize_continuous_client(args.ipaddress)
    polling_state = {'failed_cycles': 0}
    
    try:
        _continuous_polling_loop(args, client, polling_state)
    except KeyboardInterrupt:
        print("\nPolling stopped by user (Ctrl+C)")
        setup_logging().info("Polling stopped by user interrupt")
    finally:
        _cleanup_client(client)


def _initialize_continuous_client(ipaddress):
    """Initialize client for continuous polling"""
    client, error_msg = create_modbus_connection(ipaddress)
    if client is None:
        clear_screen()
        print(f"Cannot connect to Modbus device: {error_msg}")
        exit(1)
    return client


def _continuous_polling_loop(args, client, polling_state):
    """Main continuous polling loop"""
    while True:
        table = create_output_table(args.filepath, args.ipaddress, args.offset, args.device, client)
        
        if isinstance(table, str):
            print(f"Cannot create table: {table}")
            break
        
        client = _handle_polling_cycle(table, client, args, polling_state)
        _display_continuous_poll_result(table, args, polling_state)
        time.sleep(args.poll_frequency)


def _handle_polling_cycle(table, client, args, polling_state):
    """Handle single polling cycle and connection management"""
    has_comm_errors = (hasattr(table, 'communication_errors') and 
                      table.communication_errors > 0)
    
    if has_comm_errors:
        polling_state['failed_cycles'] += 1
        return _handle_failed_cycle(client, args.ipaddress, polling_state)
    else:
        polling_state['failed_cycles'] = 0
        return client


def _handle_failed_cycle(client, ipaddress, polling_state):
    """Handle failed polling cycle and connection recreation"""
    if polling_state['failed_cycles'] >= 3:
        setup_logging().info(f"Attempting to recreate connection after {polling_state['failed_cycles']} failed cycles")
        _cleanup_client(client)
        
        client, error_msg = create_modbus_connection(ipaddress)
        polling_state['failed_cycles'] = 0
        
        if client is None:
            setup_logging().error(f"Failed to recreate connection: {error_msg}")
    
    return client


def _display_single_poll_result(table, args):
    """Display single poll result"""
    clear_screen()
    print(f"Polling device from template: {args.filepath}")
    print(f"Device IP: {args.ipaddress} | Device ID: {args.device}")
    print(table)
    input("Hit a key")


def _display_continuous_poll_result(table, args, polling_state):
    """Display continuous poll result with status"""
    clear_screen()
    
    status_msg = get_connection_status_message(table)
    if polling_state['failed_cycles'] > 0:
        status_msg += f" (Retry in {3-polling_state['failed_cycles']} cycles)"
    
    print(status_msg)
    print(f"Polling device from template: {args.filepath}")
    print(f"Device IP: {args.ipaddress} | Device ID: {args.device}")
    print(table)
    print(f"\nPolling every {args.poll_frequency} seconds... (Press Ctrl+C to stop)")


def _cleanup_client(client):
    """Clean up client connection"""
    if client:
        client.close()
        setup_logging().info("Modbus connection closed")

def launch_gui(args):
    """Launch GUI interface"""
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox, simpledialog
    
    class ModbusGUI:
        def __init__(self, args):
            self.args = args
            self.root = tk.Tk()
            self.root.title("Modbus Device Poller")
            self.root.geometry("1100x700")
            
            # Variables
            self.template_file = tk.StringVar(value=args.filepath if args.filepath else "")
            self.ip_address = tk.StringVar(value=args.ipaddress)
            self.port = tk.StringVar(value="502")
            self.device_id = tk.StringVar(value=str(args.device))
            self.offset_var = tk.StringVar(value=str(args.offset) if args.offset else "None")
            self.status_message = tk.StringVar(value="Ready")
            self.full_filepath = args.filepath if args.filepath else ""
            
            self.setup_menu()
            self.setup_widgets()
            
        def setup_menu(self):
            menubar = tk.Menu(self.root)
            self.root.config(menu=menubar)
            
            file_menu = tk.Menu(menubar, tearoff=0)
            menubar.add_cascade(label="File", menu=file_menu)
            file_menu.add_command(label="Export CSV...", command=self.export_csv)
            file_menu.add_command(label="Export Excel...", command=self.export_excel)
            
            settings_menu = tk.Menu(menubar, tearoff=0)
            menubar.add_cascade(label="Settings", menu=settings_menu)
            settings_menu.add_command(label="Manage Logs", command=self.manage_logs)
            settings_menu.add_command(label="Set Offset", command=self.set_offset)
            
            help_menu = tk.Menu(menubar, tearoff=0)
            menubar.add_cascade(label="Help", menu=help_menu)
            help_menu.add_command(label="Usage Guide", command=self.show_help)
            help_menu.add_separator()
            help_menu.add_command(label="About", command=self.show_about)
            
        def setup_widgets(self):
            # Template file selection
            frame1 = ttk.Frame(self.root, padding="10")
            frame1.pack(fill=tk.X)
            
            ttk.Label(frame1, text="Template:").pack(side=tk.LEFT)
            self.template_entry = ttk.Entry(frame1, textvariable=self.template_file, width=100)
            self.template_entry.pack(side=tk.LEFT, padx=(5,5))
            self.placeholder_text = "Load template (CSV)..."
            self._set_placeholder()
            self.template_entry.bind('<FocusIn>', self._clear_placeholder)
            self.template_entry.bind('<FocusOut>', self._restore_placeholder)
            self.template_entry.configure(state='readonly')
            ttk.Button(frame1, text="Browse", command=self.browse_file).pack(side=tk.LEFT)
            
            # Connection settings
            frame2 = ttk.Frame(self.root, padding="10")
            frame2.pack(fill=tk.X)
            
            ttk.Label(frame2, text="IP:").grid(row=0, column=0, sticky=tk.W)
            ttk.Entry(frame2, textvariable=self.ip_address, width=15).grid(row=0, column=1, padx=5)
            
            ttk.Label(frame2, text="Port:").grid(row=0, column=2, sticky=tk.W, padx=(10,0))
            ttk.Entry(frame2, textvariable=self.port, width=8).grid(row=0, column=3, padx=5)
            
            ttk.Label(frame2, text="Device ID:").grid(row=0, column=4, sticky=tk.W, padx=(10,0))
            ttk.Entry(frame2, textvariable=self.device_id, width=8).grid(row=0, column=5, padx=5)
            
            ttk.Label(frame2, text="Offset:").grid(row=0, column=6, sticky=tk.W, padx=(10,0))
            ttk.Combobox(frame2, textvariable=self.offset_var, values=["None", "-1", "+1"], width=5, state="readonly").grid(row=0, column=7, padx=5)
            
            # Poll button
            frame3 = ttk.Frame(self.root, padding="10")
            frame3.pack(fill=tk.X)
            ttk.Button(frame3, text="Poll Device", command=self.poll_device).pack()
            
            # Status message
            frame_status = ttk.Frame(self.root, padding="5")
            frame_status.pack(fill=tk.X)
            ttk.Label(frame_status, textvariable=self.status_message, foreground="blue").pack()
            
            # Output area
            frame4 = ttk.Frame(self.root, padding="10")
            frame4.pack(fill=tk.BOTH, expand=True)
            
            # Treeview for table output
            columns = ("Name", "Vendor", "Type", "Address", "Value", "Method", "FC", "Units", "Raw")
            self.tree = ttk.Treeview(frame4, columns=columns, show="headings", height=15)
            
            for col in columns:
                self.tree.heading(col, text=col)
                self.tree.column(col, width=80)
            
            scrollbar = ttk.Scrollbar(frame4, orient=tk.VERTICAL, command=self.tree.yview)
            self.tree.configure(yscrollcommand=scrollbar.set)
            
            self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
            
        def abbreviate_path(self, path):
            """Abbreviate file path like fish shell"""
            import os
            
            # Replace home directory with ~
            home = os.path.expanduser("~")
            if path.startswith(home):
                path = "~" + path[len(home):]
            
            # Split path into parts
            parts = path.split(os.sep)
            if len(parts) <= 2:
                return path
            
            # Abbreviate all parts except the last one
            abbreviated = []
            for part in parts[:-1]:
                if part and part != "~":
                    abbreviated.append(part[0])
                else:
                    abbreviated.append(part)
            
            # Add the full filename at the end
            abbreviated.append(parts[-1])
            
            return os.sep.join(abbreviated)
        
        def _set_placeholder(self):
            if not self.template_file.get():
                self.template_entry.configure(state='normal')
                self.template_file.set(self.placeholder_text)
                self.template_entry.configure(foreground='grey')
                self.template_entry.configure(state='readonly')

        def _clear_placeholder(self, event=None):
            if self.template_file.get() == self.placeholder_text:
                self.template_entry.configure(state='normal')
                self.template_file.set("")
                self.template_entry.configure(foreground='black')
                self.template_entry.configure(state='readonly')

        def _restore_placeholder(self, event=None):
            if not self.template_file.get():
                self._set_placeholder()

        def browse_file(self):
            filename = filedialog.askopenfilename(
                title="Select Template File",
                filetypes=[("CSV files", "*.csv"), ("All files", "*.*")])
            if filename:
                # Store full path but display abbreviated version
                self.full_filepath = filename
                abbreviated = self.abbreviate_path(filename)
                self.template_entry.configure(state='normal')
                self.template_file.set(abbreviated)
                self.template_entry.configure(foreground='black')
                self.template_entry.configure(state='readonly')
                self.update_headers(filename)
                self.preview_template(filename)
                
        def update_headers(self, filename):
            """Update column headers based on file type"""
            headers = ("Name", "Description", "Type", "Address", "Value", "Method", "FC", "Units", "Raw")
            window_width = 900
            
            # Update treeview headers
            for i, header in enumerate(headers):
                self.tree.heading(f"#{i+1}", text=header)
            
            # Resize window to fit headers
            current_height = self.root.winfo_height()
            self.root.geometry(f"{window_width}x{current_height}")

        def preview_template(self, filename):
            """Display template registers with blank values when file is loaded"""
            try:
                # Clear previous results
                for item in self.tree.get_children():
                    self.tree.delete(item)

                config_data = read_config_file(filename)
                for rList in config_data:
                    register_order = rList.get('Associated Register Order', '0')
                    function_code = rList.get('Modbus Function Code', '3')
                    row = [
                        rList.get('Standard Attribute Name', ''),
                        rList.get('Vendor Attribute Name', '') if pd.notna(rList.get('Vendor Attribute Name', '')) else '',
                        get_register_type(function_code),
                        str(register_order),
                        '',  # Value - blank until polled
                        rList.get('Conversion Method', ''),
                        function_code,
                        rList.get('Units', '') if pd.notna(rList.get('Units', '')) else '',
                        ''   # Raw - blank until polled
                    ]
                    self.tree.insert("", tk.END, values=row)
                self.status_message.set(f"Template loaded: {len(config_data)} registers. Press Poll to read values.")
            except Exception as e:
                self.status_message.set(f"Error loading template: {str(e)}")
                
        def validate_inputs(self):
            """Validate IP, port, and device ID inputs"""
            import re
            
            # Validate template file
            if not self.full_filepath:
                return False, "Please select a template file"
            
            # Validate IP address
            ip = self.ip_address.get().strip()
            ip_pattern = r'^(\d{1,3}\.){3}\d{1,3}$'
            if not re.match(ip_pattern, ip):
                return False, "Invalid IP address format"
            
            # Check IP octets are 0-255
            octets = ip.split('.')
            if not all(0 <= int(octet) <= 255 for octet in octets):
                return False, "IP address octets must be 0-255"
            
            # Validate port
            try:
                port = int(self.port.get())
                if not 1 <= port <= 65535:
                    return False, "Port must be between 1-65535"
            except ValueError:
                return False, "Port must be a number"
            
            # Validate device ID
            try:
                device_id = int(self.device_id.get())
                if not 1 <= device_id <= 247:
                    return False, "Device ID must be between 1-247"
            except ValueError:
                return False, "Device ID must be a number"
            
            return True, "Valid"
        
        def poll_device(self):
            try:
                # Validate inputs first
                valid, message = self.validate_inputs()
                if not valid:
                    self.status_message.set(f"Validation Error: {message}")
                    messagebox.showerror("Validation Error", message)
                    return
                
                self.status_message.set("Polling device...")
                self.root.update()
                
                # Clear previous results
                for item in self.tree.get_children():
                    self.tree.delete(item)
                
                # Update args with GUI values
                self.args.filepath = self.full_filepath if hasattr(self, 'full_filepath') else self.template_file.get()
                self.args.ipaddress = self.ip_address.get()
                self.args.device = int(self.device_id.get())
                self.args.offset = None if self.offset_var.get() == "None" else self.offset_var.get()
                
                # Create table
                table = create_output_table(self.args.filepath, self.args.ipaddress, 
                                          self.args.offset, self.args.device, port=int(self.port.get()))
                
                if isinstance(table, str):
                    self.status_message.set(f"Error: {table}")
                    messagebox.showerror("Error", table)
                    return
                
                # Populate treeview
                for row in table._rows:
                    self.tree.insert("", tk.END, values=row)
                
                # Update status with connection info
                status_msg = get_connection_status_message(table)
                self.status_message.set(status_msg)
                    
            except Exception as e:
                error_msg = f"Polling failed: {str(e)}"
                self.status_message.set(error_msg)
                messagebox.showerror("Error", error_msg)
                
        def _get_tree_data(self):
            """Extract current treeview data as a list of dicts."""
            columns = self.tree["columns"]
            rows = []
            for item in self.tree.get_children():
                rows.append(dict(zip(columns, self.tree.item(item)["values"])))
            return columns, rows
        
        def export_csv(self):
            from tkinter import filedialog
            columns, rows = self._get_tree_data()
            if not rows:
                messagebox.showwarning("Export", "No data to export.")
                return
            path = filedialog.asksaveasfilename(defaultextension=".csv",
                filetypes=[("CSV files", "*.csv")])
            if not path:
                return
            df = pd.DataFrame(rows, columns=columns)
            df.to_csv(path, index=False)
            messagebox.showinfo("Export", f"Saved to {path}")
        
        def export_excel(self):
            from tkinter import filedialog
            columns, rows = self._get_tree_data()
            if not rows:
                messagebox.showwarning("Export", "No data to export.")
                return
            path = filedialog.asksaveasfilename(defaultextension=".xlsx",
                filetypes=[("Excel files", "*.xlsx")])
            if not path:
                return
            df = pd.DataFrame(rows, columns=columns)
            df.to_excel(path, index=False)
            messagebox.showinfo("Export", f"Saved to {path}")
        
        def manage_logs(self):
            choice = simpledialog.askstring("Manage Logs", 
                "Enter action (purge/day/week/keep):", initialvalue="day")
            if choice in ['purge', 'day', 'week', 'keep']:
                manage_log_files(choice)
                messagebox.showinfo("Success", f"Log management: {choice}")
                
        def set_offset(self):
            choice = simpledialog.askstring("Set Offset", 
                "Enter offset (None/-1/+1):", initialvalue=self.offset_var.get())
            if choice in ['None', '-1', '+1']:
                self.args.offset = None if choice == 'None' else choice
                self.offset_var.set(choice)
                messagebox.showinfo("Success", f"Offset set to: {choice}")
                
        def show_help(self):
            help_win = tk.Toplevel(self.root)
            help_win.title("Usage Guide")
            help_win.geometry("500x400")
            
            text = tk.Text(help_win, wrap=tk.WORD, padx=10, pady=10)
            text.pack(fill=tk.BOTH, expand=True)
            
            help_text = (
                "MODBUS DEVICE POLLER - Usage Guide\n\n"
                "1. SELECT TEMPLATE\n"
                "   Click 'Browse' to load a device template file.\n\n"
                "   Supported format:\n"
                "   • CSV - Register list configuration\n"
                "     (see doc/USER_MANUAL.md for CSV format details)\n\n"
                "2. CONNECTION SETTINGS\n"
                "   IP: Target Modbus device IP address\n"
                "   Port: Modbus TCP port (default: 502)\n"
                "   Device ID: Modbus slave ID (1-247)\n\n"
                "3. POLL DEVICE\n"
                "   Click 'Poll Device' to read registers.\n"
                "   Results display in the table below.\n\n"
                "SETTINGS MENU\n"
                "   Manage Logs: Control log file retention\n"
                "   Set Offset: Shift register addresses by -1/+1\n\n"
                "SUPPORTED CONVERSION METHODS\n"
                "   uint_16 / int_16: 16-bit integer\n"
                "   uint_32 / int_32: 32-bit integer (2 registers)\n"
                "   is_bit_set: Extract specific bit from register\n"
                "   uint_16_invert: Inverted binary logic\n\n"
                "MODBUS FUNCTION CODES\n"
                "   1: Read Coils\n"
                "   2: Read Discrete Inputs\n"
                "   3: Read Holding Registers\n"
                "   4: Read Input Registers\n"
            )
            text.insert(tk.END, help_text)
            text.configure(state='disabled')
            
        def show_about(self):
            about_text = (
                "Modbus Device Poller\n\n"
                "A troubleshooting and monitoring tool for\n"
                "polling Modbus TCP devices.\n\n"
                "Intended for Industrial Automation\n"
                "Engineers, Controls Engineers, and\n"
                "Field Service Technicians."
            )
            messagebox.showinfo("About", about_text)
                
        def run(self):
            self.root.mainloop()
    
    gui = ModbusGUI(args)
    gui.run()

def main():
    args = parse_arguments()
    
    if args.gui_mode:
        launch_gui(args)
    else:
        if not args.filepath:
            args.filepath = 'regList.csv'
        run_polling(args)

if __name__ == "__main__":
    main()
