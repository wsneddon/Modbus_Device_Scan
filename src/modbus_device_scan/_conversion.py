"""Provides conversion functions for Meglo hex data."""
import hashlib
import re
import struct
from binascii import unhexlify
from datetime import datetime, time, timezone
from typing import Any, Optional, Union

DEFAULT_VALUE = None


class NibbleLengthMismatchException(Exception):
    """
    Raised when the number of received nibbles does not match the number of nibbles required for a conversion method.
    """

    def __init__(self, actual_len, expected_len):
        self.value = f'Unexpected number of nibbles: {actual_len}. Expected {expected_len} nibbles.'


class ConversionMethodNotFoundException(Exception):
    """
    Raised when an unimplemented conversion method is used.
    """

    def __init__(self):
        self.value = 'Unimplemented conversion method'


class ValueOutOfRangeException(Exception):
    """
    Raised when a translated value exceeds the specified minimum or maximum range.
    """

    def __init__(self, value, minimum: Union[str, int] = "N/A", maximum: Union[str, int] = "N/A"):
        self.value = f'Value {value} exceeds specified range [{minimum}, {maximum}].'


def convert_registers_to_value(registers, conversion_method):
    """Convert register values using the conversion module"""
    if not registers:
        if conversion_method == 'ascii':
            return ""
        return 0
    
    try:
        hex_data = ''.join(f'{reg:04x}' for reg in registers)
        return convert_hex_value(hex_data, conversion_method)
        
    except ConversionMethodNotFoundException:
        suggestions = []
        if 'curve' in conversion_method.lower() or conversion_method == 'uint_16':
            suggestions.append("Consider 'abb_ekip_l_curve_type' for curve types")
        if 'trip' in conversion_method.lower():
            suggestions.append("Consider 'abb_ekip_last_trip_cause'")
        
        suggestion_text = f" - {', '.join(suggestions)}" if suggestions else ""
        return f"CHECK_JSON: '{conversion_method}' not found{suggestion_text}"
        
    except Exception as e:
        return f"CONVERSION_ERROR: {conversion_method}"

def fallback_conversion(registers, conversion_method):
    """Fallback conversions for methods not in the main conversion module"""
    try:
        method_aliases = {
            'uint32': 'uint_32',
            'int32': 'int_32', 
            'float32': 'float',
            'bool': lambda r: 'True' if r[0] == 1 else 'False',
            'ascii': lambda r: _convert_ascii_fallback(r),
            'ascii_generic_device_time': lambda r: _convert_ascii_fallback(r),
            'ascii_flores_vfi_event_timestamp': lambda r: _convert_flores_timestamp(r),
            'ascii_janitza_device_time': lambda r: _convert_janitza_timestamp(r),
            'uint_8': lambda r: r[0] & 0xFF,
            'double': 'float'
        }
        
        if conversion_method in method_aliases:
            alias = method_aliases[conversion_method]
            if callable(alias):
                return alias(registers)
            else:
                hex_data = ''.join(f'{reg:04x}' for reg in registers)
                return convert_hex_value(hex_data, alias)
        
        return f"UNSUPPORTED_CONVERSION: {conversion_method}"
        
    except Exception:
        return registers[0] if registers else 0

def _convert_flores_timestamp(registers):
    """Convert 12 registers to Flores VFI timestamp format"""
    if len(registers) < 12:
        return "INSUFFICIENT_REGISTERS"
    
    chars = [chr(reg) for reg in registers[:12]]
    hour = chars[4] + chars[5]
    minute = chars[2] + chars[3] 
    second = chars[0] + chars[1]
    day = chars[6] + chars[7]
    month = chars[8] + chars[9]
    year = chars[10] + chars[11]
    
    return f"{hour}:{minute}:{second} {day}/{month}/{year}"

def _convert_janitza_timestamp(registers):
    """Convert 6 registers to Janitza timestamp format"""
    if len(registers) < 6:
        return "INSUFFICIENT_REGISTERS"
    
    day, month, year, hour, minute, second = [f"{registers[i]:02d}" for i in range(6)]
    return f"{hour}:{minute}:{second} {day}/{month}/{year}"

def _convert_ascii_fallback(registers):
    """Fallback ASCII conversion that handles embedded nulls correctly"""
    if not registers:
        return ""
    
    chars = []
    for reg in registers:
        high_byte = (reg >> 8) & 0xFF
        low_byte = reg & 0xFF
        chars.append(chr(high_byte))
        chars.append(chr(low_byte))
    
    result = ''.join(chars).rstrip('\x00 ')
    return result.replace('\x00', '')

def _convert_ascii(raw):
    """
    ASCII text conversion function. Unpacks the input as a UTF-8 string, and removes any left/right whitespace and
    a null terminating character if they exist.
    :param str raw: hex value
    :return: the ASCII text represented by the input
    """
    raw_length = len(raw) // 2
    struct_format = f"{raw_length}s"
    ascii_text = _convert_struct(struct_format)(raw).decode('utf-8')
    return ascii_text.split('\0')[0].strip()


def _convert_ascii_multi(raw):
    """
    ASCII text conversion function for multiple registers. Converts concatenated hex values to ASCII text.
    :param str raw: concatenated hex value from multiple registers
    :return: the ASCII text represented by the input
    """
    try:
        # Convert hex string to bytes, then decode as ASCII
        hex_bytes = bytes.fromhex(raw)
        ascii_text = hex_bytes.decode('ascii', errors='ignore')
        # Remove null characters and strip whitespace
        return ascii_text.replace('\x00', '').strip()
    except ValueError:
        return raw  # Return original if conversion fails


def _convert_ascii_generic_device_time(raw):
    """
    Timestamp conversion function. Six registers are used as input in the following order:
    Year + Month + Day + Hour + Min + Sec.
    :param str raw: hex value of six registers
    :return: the timestamp represented by the input YYYY-MM-DD HH:mm:ss
    """

    expected_six_register_length = 24
    raw_length = len(raw)
    if raw_length != expected_six_register_length:
        raise NibbleLengthMismatchException(raw_length, expected_six_register_length)
    [year, month, day, hour, minute, second] = _string_to_int_list(raw)
    try:
        date_item = datetime(year, month, day, hour, minute, second, tzinfo=timezone.utc)
        formatted_date = datetime.strftime(date_item, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return DEFAULT_VALUE

    return formatted_date


def _convert_ascii_generic_device_time_numeric(raw):
    """
    Timestamp conversion function. Six registers are used as input in the following order:
    Year + Month + Day + Hour + Min + Sec.
    :param str raw: hex value of six registers
    :return: The timestamp as a Double of epoch seconds
    """
    expected_six_register_length = 24
    raw_length = len(raw)
    if raw_length != expected_six_register_length:
        raise NibbleLengthMismatchException(raw_length, expected_six_register_length)
    [year, month, day, hour, minute, second] = _string_to_int_list(raw)
    try:
        date_item = datetime(year, month, day, hour, minute, second, tzinfo=timezone.utc)
        epoch_seconds = date_item.timestamp()
    except ValueError:
        return DEFAULT_VALUE

    return epoch_seconds


def _convert_ascii_generic_device_time_uint_32(raw):
    """
    Timestamp conversion function. Twelve registers are used as input in the following order:
    Year (2 regs) + Month (2 regs) + Day (2 regs) + Hour (2 regs) + Min (2 regs) + Sec (2 regs).
    :param str raw: hex value of twelve registers
    :return: the timestamp represented by the input YYYY-MM-DD HH:mm:ss
    """

    expected_twelve_register_length = 48
    raw_length = len(raw)
    if raw_length != expected_twelve_register_length:
        raise NibbleLengthMismatchException(raw_length, expected_twelve_register_length)
    [year, month, day, hour, minute, second] = _string_to_int_list(raw, 8)
    try:
        date_item = datetime(year, month, day, hour, minute, second, tzinfo=timezone.utc)
        formatted_date = datetime.strftime(date_item, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return DEFAULT_VALUE

    return formatted_date


def _convert_ascii_generic_device_time_uint_32_numeric(raw):
    """
    Timestamp conversion function. Twelve registers are used as input in the following order:
    Year (2 regs) + Month (2 regs) + Day (2 regs) + Hour (2 regs) + Min (2 regs) + Sec (2 regs).
    :param str raw: hex value of twelve registers
    :return: The timestamp as a Double of epoch seconds
    """
    expected_twelve_register_length = 48
    raw_length = len(raw)
    if raw_length != expected_twelve_register_length:
        raise NibbleLengthMismatchException(raw_length, expected_twelve_register_length)
    [year, month, day, hour, minute, second] = _string_to_int_list(raw, 8)
    try:
        date_item = datetime(year, month, day, hour, minute, second, tzinfo=timezone.utc)
        epoch_seconds = date_item.timestamp()
    except ValueError:
        return DEFAULT_VALUE

    return epoch_seconds


def _convert_ascii_janitza_device_time(raw):
    """
    Timestamp conversion function. Six registers are used as input in the following order:
    Day + Month + Year + Hour + Min + Sec.
    :param str raw: hex value of six registers
    :return: the timestamp represented by the input YYYY-MM-DD HH:mm:ss
    """
    expected_six_register_length = 24
    raw_length = len(raw)
    if raw_length != expected_six_register_length:
        raise NibbleLengthMismatchException(raw_length, expected_six_register_length)
    [day, month, year, hour, minute, second] = _string_to_int_list(raw)
    adjusted_month = month + 1  # Adjustment factor add months reported as 0-11
    try:
        date_item = datetime(year, adjusted_month, day, hour, minute, second, tzinfo=timezone.utc)
        formatted_date = datetime.strftime(date_item, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return DEFAULT_VALUE

    return formatted_date


def _convert_ascii_janitza_device_time_numeric(raw):
    """
    Timestamp conversion function. Six registers are used as input in the following order:
    Day + Month + Year + Hour + Min + Sec.
    :param str raw: hex value of six registers
    :return: The timestamp as a Double of epoch seconds
    """
    expected_six_register_length = 24
    raw_length = len(raw)
    if raw_length != expected_six_register_length:
        raise NibbleLengthMismatchException(raw_length, expected_six_register_length)
    [day, month, year, hour, minute, second] = _string_to_int_list(raw)
    adjusted_month = month + 1  # Adjustment factor add months reported as 0-11
    try:
        date_item = datetime(year, adjusted_month, day, hour, minute, second, tzinfo=timezone.utc)
        epoch_seconds = date_item.timestamp()
    except ValueError:
        return DEFAULT_VALUE

    return epoch_seconds


def _convert_bitmap(raw):
    """
    Bitmap conversion function
    :param str raw: hex value
    :return: the bit string (e.g. '00101000') represented by the input
    """
    bin_val = bin(int(raw, base=16))
    return bin_val[2:].zfill(16)


def _convert_eaton_date(raw):
    """
    Eaton date type conversion function. See the Eaton Power Xpert M6000 Modbus register list at
    http://www.eaton.com/Eaton/ProductsServices/Electrical/ProductsandServices/PowerQualityandMonitoring/PowerandEnergyMeters/PowerXpertMeter400060008000/index.htm#tabs-2
    for an explanation of the format.
    :param str raw: hex value
    :return: the UTC POSIX timestamp float represented by the input
    """
    raw_length = len(raw)
    if raw_length != 24:
        raise NibbleLengthMismatchException(raw_length, 24)
    [month, day, year, hour, minute, millisecond] = _string_to_int_list(raw)
    second = millisecond // 1000
    microsecond = (millisecond % 1000) * 1000
    try:
        eaton_date = datetime(year, month, day, hour, minute, second, microsecond, tzinfo=timezone.utc)
    except ValueError:
        return DEFAULT_VALUE
    return eaton_date.isoformat(timespec='seconds')


def _convert_eaton_energy(raw):
    """
    Eaton Forward/Reverse/Total/Sum Energy conversion function
    :param str raw: hex value
    :return: the unsigned long represented by the last 4 bytes of the input
    """
    raw_length = len(raw)
    if raw_length != 16:
        raise NibbleLengthMismatchException(raw_length, 16)
    energy_chunk = raw[8:]
    return _convert_uint(energy_chunk)


def _convert_eaton_net_energy(raw):
    """
    Eaton Net Energy conversion function
    :param str raw: hex value
    :return: the signed long represented by the last 4 bytes of the input
    """
    raw_length = len(raw)
    if raw_length != 16:
        raise NibbleLengthMismatchException(raw_length, 16)
    energy_chunk = raw[8:]
    return _convert_struct("!l")(energy_chunk)


def _convert_ekip_baud_rate(raw):
    """
    Ekip Baud Rate conversion function
    :param str raw: hex value
    :return: the integer baud rate represented by the input (0=9600, 1=19200, 2=38400)
    """
    exponent = _convert_uint(raw)
    if exponent > 2:
        raise ValueOutOfRangeException(exponent, 0, 2)
    return 9600 * (2 ** exponent)


def _convert_ekip_cb_poles(raw):
    """
    Ekip CB Poles Count conversion function
    :param str raw: hex value
    :return: the number of CB poles represented by the input (0=3 poles, 1=4 poles, 2=2 poles)
    """
    idx = _convert_uint(raw)
    try:
        return (3, 4, 2)[idx]
    except IndexError:
        raise ValueOutOfRangeException(idx, 0, 2)


def _convert_ekip_sw_version(raw):
    """
    Ekip Version conversion function
    :param str raw: hex value
    :return: the version number given by MSB.LSB
    """
    major = _convert_uint(raw[0:2])
    minor = _convert_uint(raw[2:4])
    return f"{major}.{minor}"


def _convert_identity(raw):
    """
    Identity conversion function
    :param str raw: hex value
    :return: the input unchanged
    """
    if raw.isdigit():
        return int(raw)
    if raw.replace('.', '', 1).isdigit():
        return float(raw)
    # Match strings representing numbers in scientific notation
    if re.match(r'^\d+(\.\d+)?e[+-]?\d+$', raw):
        return float(raw)

    return raw


def _convert_hex_no_prefix(raw):
    """
    Convert hex value to uppercase hex string without 0x prefix
    :param str raw: hex value
    :return: uppercase hex string without 0x prefix
    """
    return raw.upper()


def _convert_int8(raw):
    """
    8-bit signed integer conversion function
    :param str raw: hex value
    :return: the integer represented by the input
    """
    return _convert_struct("!b")(raw[2:4])


def _convert_kohler_date(raw):
    """
    Kohler date conversion function
    :param str raw: hex value
    :return: the date represented by the input (1st byte = DDMM in hex, 2nd byte = YYYY in hex)
    """
    raw_length = len(raw)
    if raw_length != 8:
        raise NibbleLengthMismatchException(raw_length, 8)
    day = _convert_uint(raw[0:2])
    month = _convert_uint(raw[2:4])
    year = _convert_uint(raw[4:8])
    try:
        kohler = datetime(year, month, day, tzinfo=timezone.utc)
    except ValueError:
        return DEFAULT_VALUE
    return kohler.isoformat(timespec='seconds')


def _convert_kohler_time(raw):
    """
    Kohler time conversion function
    :param str raw: hex value
    :return: the time represented by the input (byte = HHMM in hex)
    """
    raw_length = len(raw)
    if raw_length != 4:
        raise NibbleLengthMismatchException(raw_length, 4)
    hour = _convert_uint(raw[0:2])
    minute = _convert_uint(raw[2:4])
    try:
        kohler = time(hour, minute, tzinfo=timezone.utc)
    except ValueError:
        return DEFAULT_VALUE
    return kohler.isoformat(timespec='seconds')


def _convert_modulus(expected_length, reverse):
    """
    Provides a function to convert data in the Basler modbus precision and Schneider mod10/mod10000 formats with
    the given number of bits. The Basler precision format places the high order bits in the first register
    (reverse=True):
    Mod10_Value = (Register1 * 100000000) + (Register2 * 10000) + (Register3)

    The Schneider formats place the low order bits in the first register (reverse=False):
    Mod10_Value = (Register4 * 1000000000000) + (Register3 * 100000000) + (Register2 * 10000) + (Register1)

    :param int expected_length: number of bits in the raw data (it should be a multiple of 4)
    :param bool reverse: True if the register value order needs to be reversed
    :return: a function to convert a hex value from a modulo format
    """

    def _combine_modulus_values(raw):
        """Calculates the value for the Basler modbus precision and Schneider mod10/mod10000 conversions

        :param str raw: hex value
        :return: the unsigned long value of the input
        """
        raw_length = len(raw)
        if raw_length != expected_length:
            raise NibbleLengthMismatchException(raw_length, expected_length)
        nibbles = _string_to_int_list(raw)
        if reverse:
            nibbles.reverse()
        return sum(
            nibble * (10000 ** n)
            for (n, nibble) in enumerate(nibbles)
        )

    return _combine_modulus_values


def _convert_schneider_datetime(raw):
    """
    Schneider date type conversion function. See the Schneider CM4000 Modbus register list at
    https://www.schneider-electric.com/library/SCHNEIDER_ELECTRIC/SE_LOCAL/APS/206898_1F0E/CM4000_Register_List_15.020.pdf
    for an explanation of the format.
    :param str raw: hex value
    :return: the UTC POSIX timestamp float represented by the input
    """
    [month, day, year, hour, minute, second] = _string_to_int_list(raw[:12], 2)
    year += 1900
    microsecond = _convert_uint(raw[12:16]) * 1000 if len(raw) == 16 else 0
    try:
        schneider = datetime(year, month, day, hour, minute, second, microsecond, tzinfo=timezone.utc)
    except ValueError:
        return DEFAULT_VALUE
    return schneider.isoformat(timespec='seconds')


def _make_discrete_converter(conversion_map):
    """
    Make function to convert raw bytes to discrete set of values.
    :param dict conversion_map: Keys are the values to expect, values are the outputs.
    :return: Callable which takes the raw bytes to convert.
    """
    return conversion_map.get


_convert_micrologic_i2t_enable_flag = _make_discrete_converter({'0000': 1, '0001': 0})
"""
Schneider micrologic I2T enable flag. See
https://www.schneider-electric.com/resources/sites/SCHNEIDER_ELECTRIC/content/live/FAQS/211000/FA211477/en_US/Micrologic%20Communication%20Systems%20for%20A,%20P,%20and%20H%20Units.pdf
:param str raw: hex value
:return: int representing the value (1 = On; 0 = Off; None = unexpected value)
"""

_convert_micrologic_protection_enable_flag = _make_discrete_converter({'0001': 1, '0101': 0})
"""
Schneider micrologic protection enable flag. See
https://www.schneider-electric.com/resources/sites/SCHNEIDER_ELECTRIC/content/live/FAQS/211000/FA211477/en_US/Micrologic%20Communication%20Systems%20for%20A,%20P,%20and%20H%20Units.pdf
:param str raw: hex value
:return: int representing the value (1 = On; 0 = Off; None = unexpected value)
"""

_convert_cummins_generator_op_state = _make_discrete_converter({'0000': 0, '0011': 1})
"""
Cummins Generator Operational State.
:param str raw: hex value
:return: int representing the value (1 = On; 0 = Off; None = unexpected value)
"""


def _convert_struct(struct_format):
    """
    Provides a function to unpack bytes with the given struct format
    :param str struct_format: see https://docs.python.org/3.6/library/struct.html#format-strings for valid formats
    """

    def unpack_struct(raw):
        hex_bytes = unhexlify(raw)
        return struct.unpack(struct_format, hex_bytes)[0]

    return unpack_struct


def _convert_trendpoint_ip(raw):
    """
    Trendpoint IP address conversion function
    :param str raw: hex value
    :return: the IP address string
    """
    raw_length = len(raw)
    if raw_length != 16:
        raise NibbleLengthMismatchException(raw_length, 16)
    addr_parts = _string_to_int_list(raw)
    return '.'.join(str(addr_part) for addr_part in addr_parts)


def _convert_uint(raw):
    """
    Unsigned integer/long conversion function
    :param str raw: hex value
    :return: the integer/long value represented by the input
    """
    return int(raw, base=16)


def _convert_string_to_uint32_epoch_seconds(raw):
    """
    Translates hex string into a uint32 epoch seconds.
    :param str raw: hex value of 2 registers
    :return: integer timestamp in epoch seconds
    """
    raw_length = len(raw)
    if raw_length != 8:
        raise NibbleLengthMismatchException(raw_length, 8)
    uint_32_reg_1 = _convert_uint(raw[0:4])
    uint_32_reg_2 = _convert_uint(raw[4:8])
    uint_32_concated_registers = int(f"{uint_32_reg_1}{uint_32_reg_2}")
    return uint_32_concated_registers


def _convert_uint32_epoch_seconds_to_datetime(raw):
    """
    Translates uint32 epoch seconds into a timestamp
    in the format YYYY-MM-DD HH:mm:ss.
    :param str raw: hex value of 2 registers
    :return: string timestamp in the format YYYY-MM-DD HH:mm:ss
    """
    uint_32_concated_registers = _convert_string_to_uint32_epoch_seconds(raw)
    try:
        dt = datetime.fromtimestamp(uint_32_concated_registers, tz=timezone.utc)
        # Format the datetime as string
        return dt.strftime('%Y-%m-%d %H:%M:%S')
    except (OverflowError, OSError):
        return DEFAULT_VALUE


def _convert_4q_fp_pf(raw):
    """
    4Q FP PF conversion function. See the Schneider PM53XX/PM55XX Modbus register list at
    https://www.schneider-electric.us/en/faqs/FA234017/ for an explanation of the format.
    :param str raw: hex value
    :return: the 4Q FP PF float value represented by the input
    """
    if raw == 'ffc00000':
        return DEFAULT_VALUE
    float_val = _convert_struct("!f")(raw)
    if float_val > 1:
        return 2 - float_val
    elif float_val < -1:
        return -2 - float_val
    return float_val


def _string_to_int_list(raw, size=4):
    """
    Converts a hex string to an list of integers
    :param str raw: hex string
    :param int size: the number of characters in the string that make up one integer value
    :return: a list of integers
    """
    return [
        _convert_uint(raw[idx: idx + size])
        for idx in range(0, len(raw), size)
    ]


def _abb_ekip_dynamic_conversion(raw):
    """
    ABB Ekip Conversion for Short Time Pickup, Short Time Delay,
    Ground Fault Pickup and Ground Fault Delay
    :param str raw: hex value
    :return: the new register value based on breaker mode
    """
    raw_length = len(raw)
    if raw_length != 12:
        raise NibbleLengthMismatchException(raw_length, 12)
    if _convert_uint(raw[8:12]) == 0:
        return _convert_uint(raw[0:4])
    else:
        return _convert_uint(raw[4:8])


def _convert_eaton_pxm4k_pxm6k_date(raw):
    """
    Eaton PXM4000 and PXM6000 8 register timestamp conversion
    Input is assumed to be in UTC time

    The incoming string is always 32 characters wide
    Assuming positions ABCD EFGH IJKL MNOP QRST UVWX YZ12 3456
    ABCD = month
    EFGH = day
    IJKL = year
    MNOP = day of week
    QRST = hours
    UVWX = minutes
    YZ12 = seconds
    3456 = centiseconds

    Return a Double of Epoch seconds
    The initial should always be a string in Hex format.

    :param raw: Hex string timestamp 32 char long
    :return: Double of Epoch seconds
    """

    expected_input_size = 32
    raw_length = len(raw)
    if raw_length != expected_input_size:
        raise NibbleLengthMismatchException(raw_length, expected_input_size)

    [month, day, year, day_of_week, hour, minute, second, centisecond] = _string_to_int_list(raw)
    millennia_adjustment = 2000
    year = year + millennia_adjustment
    try:
        eaton_pxm4k_pxm6k_date = datetime(year=year, month=month, day=day,
                                          hour=hour, minute=minute, second=second,
                                          tzinfo=timezone.utc)
    except ValueError:
        return DEFAULT_VALUE
    return eaton_pxm4k_pxm6k_date.timestamp()


def _convert_six_register_date(raw):
    """
    Six register timestamp conversion
    Input is assumed to be in UTC time
    Year values that are less than 1000 are assumed to be reporting
    years since 1900 (Janitza UMG804) and are adjusted accordingly

    The incoming string is always 24 characters wide
    Assuming positions ABCD EFGH IJKL QRST UVWX YZ12
    ABCD = year
    EFGH = month
    IJKL = day
    QRST = hours
    UVWX = minutes
    YZ12 = seconds

    Return a Double of Epoch seconds
    The initial should always be a string in Hex format.
    :param raw: Hex string timestamp 24 char long
    :return: Double of Epoch seconds
    """

    expected_input_size = 24
    raw_length = len(raw)
    if raw_length != expected_input_size:
        raise NibbleLengthMismatchException(raw_length, expected_input_size)

    [year, month, day, hour, minute, second] = _string_to_int_list(raw)

    janitza_umg804_year_cutoff = 1000
    if year < janitza_umg804_year_cutoff:
        janitza_umg804_year_adjustment = 1900
        year = year + janitza_umg804_year_adjustment

    try:
        six_register_date = datetime(year=year, month=month, day=day,
                                     hour=hour, minute=minute, second=second,
                                     tzinfo=timezone.utc)
    except ValueError:
        return DEFAULT_VALUE
    return six_register_date.timestamp()


def _abb_ekip_l_curve_type(raw) -> str:
    curve_type = _convert_uint(raw)
    default_curve_type = "Unknown"
    return {
        0.0: "t = k/I^2",
        1.0: "60255-151 SI (k=0.14)",
        2.0: "60255-151 VI (k=13.5)",
        3.0: "60255-151 EI (k=80)",
        4.0: "t = k/I^4"
    }.get(curve_type, default_curve_type)


def _abb_ekip_last_trip_cause(raw) -> int:
    """
    ABB Ekip Conversion for Last trip cause
    :param raw: Hex string, representing the combined values of three registers from ABB Ekip in order.
    :return: Last trip cause as integer. Possible values are -1 through 14, where -1 is Unknown cause.
    """

    expected_input_size = 16
    raw_length = len(raw)
    if raw_length != expected_input_size:
        raise NibbleLengthMismatchException(raw_length, expected_input_size)

    combined_register_value = _convert_uint(raw)
    first_register = (combined_register_value >> 48) & 0xFFFF  # Extract first 16 bits
    second_register = (combined_register_value >> 32) & 0xFFFF  # Extract second 16 bits
    third_register = (combined_register_value >> 16) & 0xFFFF  # Extract third 16 bits
    fourth_register = combined_register_value & 0xFFFF  # Extract last 16 bits

    if (first_register & 0x1000) == 0:
        return 0  # "No Trip"

    trip_conditions = {
        (second_register, 0x0001): 1,  # "L Tripped"
        (second_register, 0x0002): 2,  # "S Tripped"
        (second_register, 0x0004): 3,  # "I Tripped"
        (second_register, 0x0008): 4,  # "G Tripped"
        (second_register, 0x0010): 5,  # "I Inst Tripped"
        (second_register, 0x0040): 6,  # "IU Tripped"
        (second_register, 0x0800): 7,  # "Simulated Trip"
        (second_register, 0x1000): 8,  # "UV Tripped"
        (second_register, 0x2000): 9,  # "OV Tripped"
        (third_register, 0x0008): 10,  # "RP Tripped"
        (third_register, 0x0010): 11,  # "UF Tripped"
        (third_register, 0x0020): 12,  # "OF Tripped"
        (third_register, 0x1000): 13,  # "VU Tripped"
        (fourth_register, 0x0800): 14,  # "Second I Tripped"
    }

    for (register, mask), trip in trip_conditions.items():
        if (register & mask) != 0:
            return trip

    return -1  # "Unknown"


def _convert_uint16_invert(raw: str) -> int:
    """
    Returns the numerical value of the binary string with the least significant bit inverted.
    All leading bits must be 0.

    :param raw: String in hex format of length 4 (one register)
    :return: Integer initial.toByte
    """

    expected_input_size = 4
    raw_length = len(raw)
    if raw_length != expected_input_size:
        raise NibbleLengthMismatchException(raw_length, expected_input_size)

    converted_numerical_input = _convert_uint(raw)
    leading_bits = converted_numerical_input & 0xFFFE
    if leading_bits > 0:
        raise ValueOutOfRangeException(converted_numerical_input, 0, 1)

    least_significant_bit = converted_numerical_input & 0xFFFF
    if least_significant_bit == 0:
        return 1

    return 0


def _convert_checksum_24(string: str) -> float:
    """
    Maps the input to a little endian 24-bit integer, the result lies between 0 - 16,777,215
    :param string: String in hex format
    :return: Mapped numeric value of input as a float
    """

    compute = hashlib.sha256()
    compute.update(string.encode('utf-8'))
    # Compute hash, truncate down to 3 bytes (24 bits)
    hash = compute.digest()[:3]
    # Convert the bytes to unsigned integers and interpret as a little-endian integer
    raw_value = int.from_bytes(hash, byteorder='little')
    return int(raw_value)


def _convert_ascii_flores_vfi_event_timestamp(raw):
    """
    Convert 12 registers of hex data to timestamp in epoch.
    Format: [Sec Sec Min Min Hour Hour Day Day Month Month Year Year]

    :param str raw: hex value of twelve registers
    :return: the timestamp represented by epoch seconds
    """
    expected_length = 48
    if len(raw) != expected_length:  # 12 registers * 4 bytes
        raise NibbleLengthMismatchException(len(raw), expected_length)

    # Convert each pair of 4-byte registers to integers
    values = []
    for i in range(0, 48, 8):
        reg_pair = raw[i:i + 8]
        # Convert hex to bytes and unpack as float, then to int
        byte_data = bytes.fromhex(reg_pair[4:] + reg_pair[:4])  # Mid-little endian order
        value = int(struct.unpack('!f', byte_data)[0])
        values.append(value)

    # Unpack values
    ms, minute, hour, day, month, year = values

    try:
        date_item = datetime(
            year=year,
            month=month,
            day=day,
            hour=hour,
            minute=minute,
            second=ms // 1000,
            microsecond=(ms % 1000) * 1000,
            tzinfo=timezone.utc
        )
        epoch_seconds = date_item.timestamp()
    except ValueError:
        return DEFAULT_VALUE

    return epoch_seconds


def _convert_bool(raw: str) -> str:
    """Convert to boolean string"""
    value = _convert_uint(raw)
    return 'True' if value == 1 else 'False'


def _convert_uint8(raw: str) -> int:
    """Extract low byte as uint8"""
    value = _convert_uint(raw)
    return value & 0xFF


CONVERSION_METHOD_MAP = {
    "1_reg_sint": _convert_struct("!h"),
    "1_reg_uint": _convert_uint,
    "2_reg_sint": _convert_struct("!i"),
    "2_reg_mod10": _convert_modulus(8, False),
    "2_reg_mod10_reverse": _convert_modulus(8, True),
    "3_reg_mod10": _convert_modulus(12, False),
    "3_reg_mod10_reverse": _convert_modulus(12, True),
    "4_reg_mod10": _convert_modulus(16, False),
    "4_reg_mod10_reverse": _convert_modulus(16, True),
    "4q_fp_pf": _convert_4q_fp_pf,
    "ascii": _convert_ascii,
    "ascii_generic_device_time": _convert_ascii_generic_device_time,
    "ascii_generic_device_time_numeric": _convert_ascii_generic_device_time_numeric,
    "ascii_generic_device_time_uint_32": _convert_ascii_generic_device_time_uint_32,
    "ascii_generic_device_time_uint_32_numeric": _convert_ascii_generic_device_time_uint_32_numeric,
    "ascii_janitza_device_time": _convert_ascii_janitza_device_time,
    "ascii_janitza_device_time_numeric": _convert_ascii_janitza_device_time_numeric,
    "bitmap": _convert_bitmap,
    "double": _convert_struct("!d"),
    "eaton_date": _convert_eaton_date,
    "eaton_energy": _convert_eaton_energy,
    "eaton_net_energy": _convert_eaton_net_energy,
    "ekip_baud_rate": _convert_ekip_baud_rate,
    "ekip_cb_poles": _convert_ekip_cb_poles,
    "ekip_sw_version": _convert_ekip_sw_version,
    "float": _convert_struct("!f"),
    "id": _convert_identity,
    "int_16": _convert_struct("!h"),
    "int_32": _convert_struct("!i"),
    "int_64": _convert_struct("!q"),
    "int_8": _convert_int8,
    "kohler_date": _convert_kohler_date,
    "kohler_time": _convert_kohler_time,
    "modbus_double_precision": _convert_modulus(8, True),  # to be removed
    "modbus_triple_precision": _convert_modulus(12, True),  # to be removed
    "schneider_date_time": _convert_schneider_datetime,
    "string_to_uint32_epoch_seconds": _convert_string_to_uint32_epoch_seconds,
    "trendpoint_ip": _convert_trendpoint_ip,
    "trenpoint_fw_bitmap": _convert_uint,
    "uint_8": _convert_uint,
    "uint_16": _convert_uint,
    "uint_32": _convert_uint,
    "uint32_epoch_seconds_to_datetime": _convert_uint32_epoch_seconds_to_datetime,
    "uint_48": _convert_uint,
    "uint_64": _convert_struct("!Q"),
    "micrologic_i2t_enable_flag": _convert_micrologic_i2t_enable_flag,
    "micrologic_protection_enable_flag": _convert_micrologic_protection_enable_flag,
    "cummins_generator_op_state": _convert_cummins_generator_op_state,
    "is_bit_set": _convert_uint,
    "is_bit_set_invert": _convert_uint,
    "is_in_values": _convert_uint,
    "is_in_ascii": _convert_ascii,
    "abb_ekip_dynamic_conversion": _abb_ekip_dynamic_conversion,
    "abb_ekip_l_curve_type": _abb_ekip_l_curve_type,
    "abb_ekip_last_trip_cause": _abb_ekip_last_trip_cause,
    "eaton_pxm4k_pxm6k_date": _convert_eaton_pxm4k_pxm6k_date,
    "convert_six_register_date": _convert_six_register_date,
    "uint_16_invert": _convert_uint16_invert,
    "checksum_24": _convert_checksum_24,
    "ascii_flores_vfi_event_timestamp": _convert_ascii_flores_vfi_event_timestamp,
    "ascii_janitza_device_time": _convert_ascii_janitza_device_time,
    "ascii_generic_device_time": _convert_ascii_generic_device_time,
    "ascii_multi": _convert_ascii_multi,
    "bool": _convert_bool,
    "uint_8": _convert_uint8,
    "uint32": _convert_struct("!I"),  # Alias for uint_32
    "int32": _convert_struct("!i"),   # Alias for int_32
    "float32": _convert_struct("!f"), # Alias for float
    "hex_no_prefix": _convert_hex_no_prefix,
}


def convert_hex_value(packed_numeric_data: str, conversion_method: str) -> Any:
    """
    Converts a hex value to a decimal or string value using the given conversion method
    :param str packed_numeric_data: hex value
    :param str conversion_method: key for a conversion function
    :return: the converted value
    :raises: ConversionMethodNotFoundException on unimplemented conversion method or and exception converting a value
    """
    if conversion_method in CONVERSION_METHOD_MAP:
        return CONVERSION_METHOD_MAP[conversion_method](packed_numeric_data)

    raise ConversionMethodNotFoundException


def bit_mask(number: int, bit_mask: str) -> int:
    """
    Get the result of 'number & bit_mask'
    :param number: the int number
    :param bit_mask: the bit mask raw hex value '0x0001'
    :return: 0 or 1
    """
    mask = int(bit_mask, base=16)
    if number & mask > 0:
        return 1
    return 0


def in_values(element, on_values, off_values) -> Optional[int]:
    """
    Get the result of 'values.contains(element)'
    :param element: the int number or string element
    :param on_values: the values to check if it contains the element for ON state (1)
    :param off_values: the values to check if it contains the element for OFF state (0)
    :return: 1 if it is on_values, 0 if it is in off_values and None if missing from both
    """

    if element in on_values:
        return 1

    # if no off_values given means we treat it as off by default.
    if not off_values or len(off_values) == 0 or element in off_values:
        return 0

    return None


def invert_bit(a: int):
    return int((a > 0) ^ True)
