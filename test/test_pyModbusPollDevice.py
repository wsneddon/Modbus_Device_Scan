import unittest
import sys
import os
from unittest.mock import Mock, patch, mock_open, MagicMock
import numpy as np
import pandas as pd
import tempfile

# Add src directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from modbus_device_scan.pyModbusPollDevice import (
    convert_registers_to_value, parse_register_addresses, create_enum_dict,
    mask_to_bit_number, format_enum_value, process_register_row,
    setup_logging, manage_log_files, parse_arguments, read_modbus_registers,
    apply_register_offset
)

class TestModbusPoller(unittest.TestCase):

    def test_convert_registers_uint16(self):
        result = convert_registers_to_value([65535], 'uint_16')
        self.assertEqual(result, 65535)

    def test_convert_registers_int16(self):
        result = convert_registers_to_value([100], 'int_16')
        self.assertEqual(result, 100)
        
        result = convert_registers_to_value([32767], 'int_16')
        self.assertEqual(result, 32767)

    def test_convert_registers_uint16_invert(self):
        result = convert_registers_to_value([0], 'uint_16_invert')
        self.assertEqual(result, 1)
        result = convert_registers_to_value([1], 'uint_16_invert')
        self.assertEqual(result, 0)

    def test_convert_registers_uint32(self):
        result = convert_registers_to_value([1, 2], 'uint_32')
        expected = (1 << 16) | 2
        self.assertEqual(result, expected)

    def test_convert_registers_float(self):
        # Test IEEE 754 float: 0x4048F5C3 ≈ 3.14
        registers = [0x4048, 0xF5C3]
        result = convert_registers_to_value(registers, 'float')
        self.assertAlmostEqual(result, 3.14, places=2)

    def test_process_register_row_final_address_display_single_register(self):
        """Test that Address column shows final register address after offset for single register"""
        mock_client = Mock()
        mock_client.read_holding_registers.return_value = Mock(registers=[100])
        
        rList = {
            'Standard Attribute Name': 'Test Register',
            'Vendor Attribute Name': 'Test Vendor',
            'Associated Register Order': '22',
            'Conversion Method': 'uint_16',
            'Modbus Function Code': '3',
            'Units': 'A'
        }
        
        # Test with no offset
        row = process_register_row(mock_client, rList, {}, offset=None)
        self.assertEqual(row[3], '22')  # Address column should show 22
        
        # Test with +1 offset
        row = process_register_row(mock_client, rList, {}, offset=1)
        self.assertEqual(row[3], '23')  # Address column should show 23 (22+1)
        
        # Test with -1 offset
        row = process_register_row(mock_client, rList, {}, offset=-1)
        self.assertEqual(row[3], '21')  # Address column should show 21 (22-1)

    def test_process_register_row_final_address_display_multiple_registers(self):
        """Test that Address column shows final register addresses after offset for multiple registers"""
        mock_client = Mock()
        mock_client.read_holding_registers.return_value = Mock(registers=[100, 200])
        
        rList = {
            'Standard Attribute Name': 'Test Multi Register',
            'Vendor Attribute Name': 'Test Vendor Multi',
            'Associated Register Order': '41,51,52,53',
            'Conversion Method': 'abb_ekip_last_trip_cause',
            'Modbus Function Code': '3',
            'Units': ''
        }
        
        # Test with no offset
        row = process_register_row(mock_client, rList, {}, offset=None)
        self.assertEqual(row[3], '41,51,52,53')  # Address column should show original addresses
        
        # Test with +1 offset
        row = process_register_row(mock_client, rList, {}, offset=1)
        self.assertEqual(row[3], '42,52,53,54')  # Address column should show +1 addresses
        
        # Test with -1 offset
        row = process_register_row(mock_client, rList, {}, offset=-1)
        self.assertEqual(row[3], '40,50,51,52')  # Address column should show -1 addresses

    def test_process_register_row_final_address_display_bit_register(self):
        """Test that Address column shows final register address after offset for bit registers"""
        mock_client = Mock()
        mock_client.read_holding_registers.return_value = Mock(registers=[0x1000])
        
        rList = {
            'Standard Attribute Name': 'Test Bit Register',
            'Vendor Attribute Name': 'Test Bit Vendor',
            'Associated Register Order': '41.1',
            'Conversion Method': 'is_bit_set',
            'Modbus Function Code': '3',
            'Units': '',
            'Enum': '1_closed_0_open'
        }
        
        # Test with no offset
        row = process_register_row(mock_client, rList, {}, offset=None)
        self.assertEqual(row[3], '41.1')  # Address column should show 41.1
        
        # Test with +1 offset
        row = process_register_row(mock_client, rList, {}, offset=1)
        self.assertEqual(row[3], '42.1')  # Address column should show 42.1 (41+1.1)
        
        # Test with -1 offset
        row = process_register_row(mock_client, rList, {}, offset=-1)
        self.assertEqual(row[3], '40.1')  # Address column should show 40.1 (41-1.1)

    def test_process_register_row_final_address_display_float_register(self):
        """Test that Address column shows final register addresses after offset for bit registers (CSV format)"""
        mock_client = Mock()
        mock_client.read_holding_registers.return_value = Mock(registers=[1])
        
        rList = {
            'Standard Attribute Name': 'Test Bit Register',
            'Vendor Attribute Name': 'Test Bit Vendor',
            'Associated Register Order': '41.1',  # CSV string format for bit notation
            'Conversion Method': 'is_bit_set',
            'Modbus Function Code': '3',
            'Units': ''
        }
        
        register_sequences = {}
        
        # Test with no offset
        row = process_register_row(mock_client, rList, register_sequences, offset=None)
        self.assertEqual(row[3], '41.1')  # Address column should show 41.1
        
        # Test with +1 offset
        register_sequences = {}  # Reset for next test
        row = process_register_row(mock_client, rList, register_sequences, offset=1)
        self.assertEqual(row[3], '42.1')  # Address column should show 42.1 (41+1.1)

    def test_get_register_type(self):
        """Test get_register_type function returns correct register types"""
        from modbus_device_scan.pyModbusPollDevice import get_register_type
        
        self.assertEqual(get_register_type(1), "Coil")
        self.assertEqual(get_register_type(2), "Discrete Input")
        self.assertEqual(get_register_type(3), "Holding Register")
        self.assertEqual(get_register_type(4), "Input Register")
        self.assertEqual(get_register_type(5), "Unknown")
        self.assertEqual(get_register_type("3"), "Holding Register")

    @patch('modbus_device_scan.pyModbusPollDevice.read_modbus_registers')
    def test_process_register_row_modbus_exception_tuple(self, mock_read):
        """Test Modbus exception handling when returned as tuple"""
        mock_read.return_value = (["ExceptResponce: 0x1"], "ILLEGAL FUNCTION")
        mock_client = Mock()
        
        rList = {
            'Associated Register Order': '251',
            'Standard Attribute Name': 'test_exception',
            'Conversion Method': 'uint_16',
            'Modbus Function Code': '3'
        }
        
        result = process_register_row(mock_client, rList, {})
        
        self.assertEqual(result[0], 'test_exception')  # Standard Attribute Name
        self.assertEqual(result[4], 'MODBUS_ERROR')    # Value field
        self.assertEqual(result[8], '0x1 - ILLEGAL FUNCTION')  # Raw values with hex code

    @patch('modbus_device_scan.pyModbusPollDevice.read_modbus_registers')
    def test_process_register_row_modbus_exception_list(self, mock_read):
        """Test Modbus exception handling when returned as list"""
        mock_read.return_value = ["ExceptResponce: 0x2", "ExceptResponce: 0x2"]
        mock_client = Mock()
        
        rList = {
            'Associated Register Order': '110,109',
            'Standard Attribute Name': 'test_multi_exception',
            'Conversion Method': 'uint_32',
            'Modbus Function Code': '3'
        }
        
        result = process_register_row(mock_client, rList, {})
        
        self.assertEqual(result[0], 'test_multi_exception')  # Standard Attribute Name
        self.assertEqual(result[4], 'MODBUS_ERROR')          # Value field
        self.assertEqual(result[8], '0x2 - ILLEGAL DATA ADDRESS')  # Raw values with hex code

    def test_parse_arguments_device_parameter(self):
        """Test device parameter parsing"""
        with patch('sys.argv', ['script.py', '--device', '5', '-fp', 'test.csv']):
            args = parse_arguments()
            self.assertEqual(args.device, 5)
        
        with patch('sys.argv', ['script.py', '-fp', 'test.csv']):
            args = parse_arguments()
            self.assertEqual(args.device, 1)  # Default value

    def test_convert_registers_ascii(self):
        # Test ASCII: "HELLO" = 0x48454C4C4F00
        registers = [0x4845, 0x4C4C, 0x4F00]
        result = convert_registers_to_value(registers, 'ascii')
        self.assertEqual(result, 'HELLO')

    def test_convert_registers_unknown_method(self):
        result = convert_registers_to_value([100], 'unknown_method')
        self.assertIn("CHECK_JSON", result)

    def test_convert_registers_empty_list(self):
        result = convert_registers_to_value([], 'uint_16')
        self.assertEqual(result, 0)
        
        result = convert_registers_to_value([], 'ascii')
        self.assertEqual(result, "")

    def test_parse_register_addresses_single(self):
        addresses, count, bit_num, order_str = parse_register_addresses("100")
        self.assertEqual(addresses, [100])
        self.assertEqual(count, 1)
        self.assertIsNone(bit_num)

    def test_parse_register_addresses_multiple(self):
        addresses, count, bit_num, order_str = parse_register_addresses("100,101,102")
        self.assertEqual(addresses, [100, 101, 102])
        self.assertEqual(count, 3)
        self.assertIsNone(bit_num)

    def test_parse_register_addresses_bit_notation(self):
        addresses, count, bit_num, order_str = parse_register_addresses("100.5")
        self.assertEqual(addresses, [100])
        self.assertEqual(count, 1)
        self.assertEqual(bit_num, 4)  # 5th bit is index 4

    def test_parse_register_addresses_uint32(self):
        # Test uint32 conversion method adds second register
        addresses, count, bit_num, order_str = parse_register_addresses("100", "uint_32")
        self.assertEqual(addresses, [100, 101])
        self.assertEqual(count, 2)
        self.assertIsNone(bit_num)

    def test_create_enum_dict(self):
        result = create_enum_dict("1_true_0_false")
        expected = {1: "true", 0: "false"}  # Fixed: should be int keys
        self.assertEqual(result, expected)

    def test_create_enum_dict_invalid(self):
        result = create_enum_dict("invalid_pattern")
        self.assertEqual(result, {})

    def test_mask_to_bit_number(self):
        self.assertEqual(mask_to_bit_number("0x0001"), 1)  # Bit 0 -> position 1
        self.assertEqual(mask_to_bit_number("0x0002"), 2)  # Bit 1 -> position 2
        self.assertEqual(mask_to_bit_number("0x0004"), 3)  # Bit 2 -> position 3
        self.assertEqual(mask_to_bit_number("0x1000"), 13) # Bit 12 -> position 13

    def test_mask_to_bit_number_invalid(self):
        result = mask_to_bit_number("invalid")
        self.assertEqual(result, 1)  # Default fallback

    def test_format_enum_value_with_enum(self):
        result = format_enum_value(1, "1_on_0_off")
        self.assertEqual(result, "on")

    def test_format_enum_value_default(self):
        result = format_enum_value(99, "1_on_0_off")
        self.assertEqual(result, "UNKNOWN(99)")

    def test_format_enum_value_no_enum(self):
        result = format_enum_value(42, None)
        self.assertEqual(result, "42")

    @patch('os.path.exists')
    @patch('os.makedirs')
    @patch('logging.basicConfig')
    @patch('logging.FileHandler')
    def test_setup_logging(self, mock_handler, mock_config, mock_makedirs, mock_exists):
        # Reset singleton instance to ensure fresh test
        import modbus_device_scan.pyModbusPollDevice as mdp
        mdp.LoggingManager.reset_instance()
        
        mock_exists.return_value = False
        mock_handler.return_value = Mock()
        
        logger = setup_logging()
        
        mock_makedirs.assert_called_once_with("logs")
        mock_config.assert_called_once()
        self.assertIsNotNone(logger)

    @patch('glob.glob')
    @patch('os.path.exists')
    @patch('os.remove')
    def test_manage_log_files_purge(self, mock_remove, mock_exists, mock_glob):
        mock_exists.return_value = True
        mock_glob.return_value = ['logs/test1.log', 'logs/test2.log']
        
        with patch('builtins.print') as mock_print:
            manage_log_files('purge')
            
            self.assertEqual(mock_remove.call_count, 2)
            mock_print.assert_called()

    @patch('glob.glob')
    @patch('os.path.exists')
    @patch('os.path.getmtime')
    @patch('os.remove')
    def test_manage_log_files_day(self, mock_remove, mock_getmtime, mock_exists, mock_glob):
        from datetime import datetime, timedelta
        
        mock_exists.return_value = True
        mock_glob.return_value = ['logs/old.log']
        old_time = (datetime.now() - timedelta(days=2)).timestamp()
        mock_getmtime.return_value = old_time
        
        with patch('builtins.print'):
            manage_log_files('day')
            
            mock_remove.assert_called_once_with('logs/old.log')

    def test_parse_arguments_defaults(self):
        # Test that no arguments launches GUI by default
        with patch('sys.argv', ['script.py']):
            args = parse_arguments()
            self.assertTrue(args.gui_mode)
        
        # Test with actual arguments to verify defaults
        with patch('sys.argv', ['script.py', '-fp', 'test.csv']):
            args = parse_arguments()
            self.assertEqual(args.ipaddress, '172.20.178.235')
            self.assertEqual(args.filepath, 'test.csv')
            self.assertEqual(args.poll_frequency, 2.0)
            self.assertEqual(args.poll_continuous, True)
            self.assertEqual(args.logs, 'day')
            self.assertEqual(args.offset, None)
            self.assertEqual(args.device, 1)

    def test_apply_register_offset_none(self):
        # Test no offset
        result = apply_register_offset([100, 101, 102], None)
        self.assertEqual(result, [100, 101, 102])

    def test_apply_register_offset_plus_one(self):
        # Test +1 offset
        result = apply_register_offset([100, 101, 102], '+1')
        self.assertEqual(result, [101, 102, 103])

    def test_apply_register_offset_minus_one(self):
        # Test -1 offset
        result = apply_register_offset([100, 101, 102], '-1')
        self.assertEqual(result, [99, 100, 101])

    def test_apply_register_offset_zero_clamp(self):
        # Test that negative results are clamped to 0
        result = apply_register_offset([0, 1, 2], '-1')
        self.assertEqual(result, [0, 0, 1])

    def test_read_modbus_registers_none_client(self):
        result = read_modbus_registers(None, 100, 1, 3)
        self.assertEqual(result, ([4], "CLIENT CONNECTION FAILED"))

    @patch('modbus_device_scan.pyModbusPollDevice.setup_logging')
    def test_read_modbus_registers_exception(self, mock_logging):
        mock_client = Mock()
        mock_client.read_holding_registers.side_effect = Exception("Test error")
        
        result = read_modbus_registers(mock_client, 100, 1, 3)
        self.assertEqual(result[0], [255])
        self.assertIn("COMMUNICATION ERROR", result[1])

    @patch('modbus_device_scan.pyModbusPollDevice.read_modbus_registers')
    def test_process_register_row_normal(self, mock_read):
        mock_read.return_value = [42]
        mock_client = Mock()
        
        rList = {
            'Associated Register Order': '100',
            'Standard Attribute Name': 'test_attr',
            'Vendor Attribute Name': 'vendor_test',
            'Conversion Method': 'uint_16',
            'Modbus Function Code': '3',
            'Units': 'V',
            'Enum': ''
        }
        
        result = process_register_row(mock_client, rList, {})
        
        self.assertEqual(result[0], 'test_attr')  # Standard Attribute Name
        self.assertEqual(result[1], 'vendor_test')  # Vendor Name
        self.assertEqual(result[3], '100')  # Address (moved after Type)
        self.assertEqual(result[4], '42')  # Value
        self.assertEqual(result[5], 'uint_16')  # Conversion Method

    @patch('modbus_device_scan.pyModbusPollDevice.read_modbus_registers')
    def test_process_register_row_bit_field(self, mock_read):
        mock_read.return_value = [5]  # Binary: 101, bit 0 = 1
        mock_client = Mock()
        
        rList = {
            'Associated Register Order': '100.1',  # Bit 1 (0-based bit 0)
            'Standard Attribute Name': 'bit_test',
            'Conversion Method': 'is_bit_set',
            'Modbus Function Code': '3',
            'Enum': '1_on_0_off'
        }
        
        result = process_register_row(mock_client, rList, {})
        
        self.assertEqual(result[0], 'bit_test')
        self.assertEqual(result[4], 'on')  # Value column (bit 0 of value 5 is 1, so 'on')

if __name__ == '__main__':
    unittest.main()
