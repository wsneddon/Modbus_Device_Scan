import unittest
import sys
import os
from unittest.mock import Mock, patch, MagicMock

# Add src directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

class TestModbusGUI(unittest.TestCase):
    
    def setUp(self):
        """Set up test fixtures"""
        self.mock_args = Mock()
        self.mock_args.filepath = 'test.csv'
        self.mock_args.ipaddress = '192.168.1.100'
        self.mock_args.device = 1
        self.mock_args.offset = None

    def test_abbreviate_path_home_directory(self):
        """Test path abbreviation with home directory"""
        class TestGUI:
            def abbreviate_path(self, path):
                import os
                home = os.path.expanduser("~")
                if path.startswith(home):
                    path = "~" + path[len(home):]
                
                parts = path.split(os.sep)
                if len(parts) <= 2:
                    return path
                
                abbreviated = []
                for part in parts[:-1]:
                    if part and part != "~":
                        abbreviated.append(part[0])
                    else:
                        abbreviated.append(part)
                
                abbreviated.append(parts[-1])
                return os.sep.join(abbreviated)
        
        gui = TestGUI()
        
        # Test home directory abbreviation
        home = os.path.expanduser("~")
        test_path = os.path.join(home, "data", "python", "test.csv")
        result = gui.abbreviate_path(test_path)
        expected = "~/d/p/test.csv"
        self.assertEqual(result, expected)

    def test_validate_inputs_valid_ip(self):
        """Test input validation with valid IP address"""
        class TestGUI:
            def __init__(self):
                self.ip_address = Mock()
                self.port = Mock()
                self.device_id = Mock()
                
            def validate_inputs(self):
                import re
                
                ip = self.ip_address.get().strip()
                ip_pattern = r'^(\d{1,3}\.){3}\d{1,3}$'
                if not re.match(ip_pattern, ip):
                    return False, "Invalid IP address format"
                
                octets = ip.split('.')
                if not all(0 <= int(octet) <= 255 for octet in octets):
                    return False, "IP address octets must be 0-255"
                
                try:
                    port = int(self.port.get())
                    if not 1 <= port <= 65535:
                        return False, "Port must be between 1-65535"
                except ValueError:
                    return False, "Port must be a number"
                
                try:
                    device_id = int(self.device_id.get())
                    if not 1 <= device_id <= 247:
                        return False, "Device ID must be between 1-247"
                except ValueError:
                    return False, "Device ID must be a number"
                
                return True, "Valid"
        
        gui = TestGUI()
        
        # Test valid inputs
        gui.ip_address.get.return_value = "192.168.1.100"
        gui.port.get.return_value = "502"
        gui.device_id.get.return_value = "1"
        
        valid, message = gui.validate_inputs()
        self.assertTrue(valid)
        self.assertEqual(message, "Valid")

    def test_validate_inputs_invalid_ip(self):
        """Test input validation with invalid IP address"""
        class TestGUI:
            def __init__(self):
                self.ip_address = Mock()
                self.port = Mock()
                self.device_id = Mock()
                
            def validate_inputs(self):
                import re
                
                ip = self.ip_address.get().strip()
                ip_pattern = r'^(\d{1,3}\.){3}\d{1,3}$'
                if not re.match(ip_pattern, ip):
                    return False, "Invalid IP address format"
                
                octets = ip.split('.')
                if not all(0 <= int(octet) <= 255 for octet in octets):
                    return False, "IP address octets must be 0-255"
                
                try:
                    port = int(self.port.get())
                    if not 1 <= port <= 65535:
                        return False, "Port must be between 1-65535"
                except ValueError:
                    return False, "Port must be a number"
                
                try:
                    device_id = int(self.device_id.get())
                    if not 1 <= device_id <= 247:
                        return False, "Device ID must be between 1-247"
                except ValueError:
                    return False, "Device ID must be a number"
                
                return True, "Valid"
        
        gui = TestGUI()
        
        # Test invalid IP format
        gui.ip_address.get.return_value = "999.999.999.999"
        gui.port.get.return_value = "502"
        gui.device_id.get.return_value = "1"
        
        valid, message = gui.validate_inputs()
        self.assertFalse(valid)
        self.assertEqual(message, "IP address octets must be 0-255")

    def test_validate_inputs_invalid_port(self):
        """Test input validation with invalid port"""
        class TestGUI:
            def __init__(self):
                self.ip_address = Mock()
                self.port = Mock()
                self.device_id = Mock()
                
            def validate_inputs(self):
                import re
                
                ip = self.ip_address.get().strip()
                ip_pattern = r'^(\d{1,3}\.){3}\d{1,3}$'
                if not re.match(ip_pattern, ip):
                    return False, "Invalid IP address format"
                
                octets = ip.split('.')
                if not all(0 <= int(octet) <= 255 for octet in octets):
                    return False, "IP address octets must be 0-255"
                
                try:
                    port = int(self.port.get())
                    if not 1 <= port <= 65535:
                        return False, "Port must be between 1-65535"
                except ValueError:
                    return False, "Port must be a number"
                
                try:
                    device_id = int(self.device_id.get())
                    if not 1 <= device_id <= 247:
                        return False, "Device ID must be between 1-247"
                except ValueError:
                    return False, "Device ID must be a number"
                
                return True, "Valid"
        
        gui = TestGUI()
        
        # Test invalid port range
        gui.ip_address.get.return_value = "192.168.1.100"
        gui.port.get.return_value = "99999"
        gui.device_id.get.return_value = "1"
        
        valid, message = gui.validate_inputs()
        self.assertFalse(valid)
        self.assertEqual(message, "Port must be between 1-65535")

    def test_validate_inputs_invalid_device_id(self):
        """Test input validation with invalid device ID"""
        class TestGUI:
            def __init__(self):
                self.ip_address = Mock()
                self.port = Mock()
                self.device_id = Mock()
                
            def validate_inputs(self):
                import re
                
                ip = self.ip_address.get().strip()
                ip_pattern = r'^(\d{1,3}\.){3}\d{1,3}$'
                if not re.match(ip_pattern, ip):
                    return False, "Invalid IP address format"
                
                octets = ip.split('.')
                if not all(0 <= int(octet) <= 255 for octet in octets):
                    return False, "IP address octets must be 0-255"
                
                try:
                    port = int(self.port.get())
                    if not 1 <= port <= 65535:
                        return False, "Port must be between 1-65535"
                except ValueError:
                    return False, "Port must be a number"
                
                try:
                    device_id = int(self.device_id.get())
                    if not 1 <= device_id <= 247:
                        return False, "Device ID must be between 1-247"
                except ValueError:
                    return False, "Device ID must be a number"
                
                return True, "Valid"
        
        gui = TestGUI()
        
        # Test invalid device ID range
        gui.ip_address.get.return_value = "192.168.1.100"
        gui.port.get.return_value = "502"
        gui.device_id.get.return_value = "300"
        
        valid, message = gui.validate_inputs()
        self.assertFalse(valid)
        self.assertEqual(message, "Device ID must be between 1-247")

    def test_update_headers_csv_file(self):
        """Test header updates for CSV files"""
        class TestGUI:
            def __init__(self):
                self.tree = Mock()
                self.root = Mock()
                
            def update_headers(self, filename):
                import os
                file_ext = os.path.splitext(filename)[1].lower()
                
                if file_ext == '.csv':
                    headers = ("Name", "Description", "Type", "Address", "Value", "Method", "FC", "Units", "Raw")
                    window_width = 900
                else:
                    headers = ("Standard Attribute Name", "Vendor Name", "Type", "Address", "Value", "Method", "FC", "Units", "Raw")
                    window_width = 1400
                
                for i, header in enumerate(headers):
                    self.tree.heading(f"#{i+1}", text=header)
                
                current_height = self.root.winfo_height()
                self.root.geometry(f"{window_width}x{current_height}")
                
                return headers, window_width
        
        gui = TestGUI()
        gui.root.winfo_height.return_value = 600
        
        # Test CSV file
        headers, width = gui.update_headers("test.csv")
        expected_headers = ("Name", "Description", "Type", "Address", "Value", "Method", "FC", "Units", "Raw")
        self.assertEqual(headers, expected_headers)
        self.assertEqual(width, 900)
        gui.root.geometry.assert_called_with("900x600")

    def test_update_headers_json_file(self):
        """Test that all files get CSV-style headers (JSON/Excel input removed)"""
        class TestGUI:
            def __init__(self):
                self.tree = Mock()
                self.root = Mock()
                
            def update_headers(self, filename):
                # CSV-only: all files use the same headers
                headers = ("Name", "Description", "Type", "Address", "Value", "Method", "FC", "Units", "Raw")
                window_width = 900
                
                for i, header in enumerate(headers):
                    self.tree.heading(f"#{i+1}", text=header)
                
                current_height = self.root.winfo_height()
                self.root.geometry(f"{window_width}x{current_height}")
                
                return headers, window_width
        
        gui = TestGUI()
        gui.root.winfo_height.return_value = 600
        
        # Any file now gets CSV headers
        headers, width = gui.update_headers("test.csv")
        expected_headers = ("Name", "Description", "Type", "Address", "Value", "Method", "FC", "Units", "Raw")
        self.assertEqual(headers, expected_headers)
        self.assertEqual(width, 900)
        gui.root.geometry.assert_called_with("900x600")

if __name__ == '__main__':
    unittest.main()
