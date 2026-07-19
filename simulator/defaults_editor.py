#!/usr/bin/env python3
"""Simulator Defaults Editor - Create default register values for Modbus simulator templates."""
import json
import struct
import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox


# Conversion methods that use 2 registers as IEEE 754 float
FLOAT_METHODS = {'float', 'float32'}
# Conversion methods that use 2 registers as 32-bit unsigned int
UINT32_METHODS = {'uint_32', 'int_32'}
# Conversion methods that use 1 register
UINT16_METHODS = {'uint_16', 'int_16', 'uint_16_invert'}
# Bit field methods (value is 0 or 1 per bit)
BIT_METHODS = {'is_bit_set', 'is_bit_set_invert'}


def pack_float(value, reg_order):
    """Pack float into registers following associatedRegisterOrder."""
    packed = struct.pack('!f', float(value))
    first = int.from_bytes(packed[0:2], 'big')
    second = int.from_bytes(packed[2:4], 'big')
    return {str(reg_order[0]): first, str(reg_order[1]): second}


def pack_uint32(value, reg_order):
    """Pack uint32 into registers following associatedRegisterOrder."""
    packed = struct.pack('!I', int(value))
    first = int.from_bytes(packed[0:2], 'big')
    second = int.from_bytes(packed[2:4], 'big')
    return {str(reg_order[0]): first, str(reg_order[1]): second}


def pack_uint16(value, reg_order):
    """Pack uint16 into a single register."""
    return {str(reg_order[0]): int(value) & 0xFFFF}


def pack_bits(bit_values, reg_addr):
    """Pack bit field values into a single register."""
    reg_val = 0
    for bit_num, val in bit_values.items():
        if val:
            reg_val |= (1 << bit_num)
    return {str(reg_addr): reg_val}


def parse_template(filepath):
    """Parse template and return list of editable segments."""
    with open(filepath) as f:
        template = json.load(f)

    segments = []
    for seg in template.get('segments', []):
        regs = [int(r) for r in seg.get('associatedRegisterOrder', [])]
        method = seg.get('conversionMethod', '')
        name = seg.get('standardAttributeName', '')
        units = seg.get('units', '')
        bit_fields = seg.get('bitFields', [])

        if bit_fields:
            # Each bit field is a separate editable row
            for bf in bit_fields:
                mask = int(bf.get('mask', '0x0'), 16)
                bit_num = (mask & -mask).bit_length() - 1
                segments.append({
                    'name': bf.get('standard_attribute_name', bf.get('cpl_point_name', '')),
                    'registers': regs,
                    'method': bf.get('conversionMethod', 'is_bit_set'),
                    'units': '',
                    'bit_number': bit_num,
                    'bit_register': regs[0] if regs else 0,
                    'is_bit': True,
                })
        elif name and regs:
            segments.append({
                'name': name,
                'registers': regs,
                'method': method,
                'units': units,
                'is_bit': False,
            })

    return segments, template.get('templateName', os.path.basename(filepath))


class DefaultsEditorGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Simulator Defaults Editor")
        self.root.geometry("700x600")

        self.segments = []
        self.value_entries = []
        self.template_path = None

        self._setup_toolbar()
        self._setup_table()

    def _setup_toolbar(self):
        toolbar = ttk.Frame(self.root, padding="5")
        toolbar.pack(fill=tk.X)

        ttk.Button(toolbar, text="Open Template", command=self._open_template).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="Load Defaults", command=self._load_defaults).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="Save Defaults", command=self._save_defaults).pack(side=tk.LEFT, padx=2)

        self.template_label = ttk.Label(toolbar, text="No template loaded")
        self.template_label.pack(side=tk.LEFT, padx=10)

    def _setup_table(self):
        container = ttk.Frame(self.root)
        container.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Scrollable canvas
        canvas = tk.Canvas(container)
        scrollbar = ttk.Scrollbar(container, orient=tk.VERTICAL, command=canvas.yview)
        self.scroll_frame = ttk.Frame(canvas)

        self.scroll_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=self.scroll_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Mouse wheel scrolling
        canvas.bind_all("<MouseWheel>", lambda e: canvas.yview_scroll(-1 * (e.delta // 120), "units"))

    def _open_template(self):
        filepath = filedialog.askopenfilename(
            title="Select Template",
            initialdir=os.path.join(os.path.dirname(__file__), '..', 'templates'),
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")])
        if not filepath:
            return

        self.template_path = filepath
        self.segments, template_name = parse_template(filepath)
        self.template_label.config(text=template_name)
        self._build_form()

    def _build_form(self):
        # Clear existing
        for widget in self.scroll_frame.winfo_children():
            widget.destroy()
        self.value_entries = []

        # Headers
        ttk.Label(self.scroll_frame, text="Attribute", font=("", 10, "bold"), width=30).grid(row=0, column=0, sticky=tk.W, padx=2)
        ttk.Label(self.scroll_frame, text="Type", font=("", 10, "bold"), width=10).grid(row=0, column=1, padx=2)
        ttk.Label(self.scroll_frame, text="Registers", font=("", 10, "bold"), width=12).grid(row=0, column=2, padx=2)
        ttk.Label(self.scroll_frame, text="Value", font=("", 10, "bold"), width=15).grid(row=0, column=3, padx=2)
        ttk.Label(self.scroll_frame, text="Units", font=("", 10, "bold"), width=8).grid(row=0, column=4, padx=2)

        for i, seg in enumerate(self.segments, start=1):
            ttk.Label(self.scroll_frame, text=seg['name'], width=30, anchor=tk.W).grid(row=i, column=0, sticky=tk.W, padx=2)
            ttk.Label(self.scroll_frame, text=seg['method'], width=10).grid(row=i, column=1, padx=2)
            reg_str = ','.join(str(r) for r in seg['registers'])
            if seg['is_bit']:
                reg_str += f".{seg['bit_number']}"
            ttk.Label(self.scroll_frame, text=reg_str, width=12).grid(row=i, column=2, padx=2)

            entry = ttk.Entry(self.scroll_frame, width=15)
            entry.grid(row=i, column=3, padx=2)

            # Preload defaults
            default = self._get_preload_value(seg)
            if default is not None:
                entry.insert(0, str(default))

            self.value_entries.append(entry)

            ttk.Label(self.scroll_frame, text=seg.get('units', ''), width=8).grid(row=i, column=4, padx=2)

    def _get_preload_value(self, seg):
        """Return a sensible default value based on attribute name and type."""
        name = seg['name'].lower()
        method = seg['method']

        if method in FLOAT_METHODS:
            # L-N voltages
            if 'voltage' in name and any(x in name for x in ['a-n', 'b-n', 'c-n', 'l-n']):
                return 277.0
            # L-L voltages
            if 'voltage' in name and any(x in name for x in ['a-b', 'b-c', 'c-a', 'l-l']):
                return 480.0
            return 0.0
        if method in UINT32_METHODS:
            return 0
        if method in UINT16_METHODS:
            return 0
        return None

    def _save_defaults(self):
        if not self.segments:
            messagebox.showwarning("No Template", "Open a template first.")
            return

        registers = {}
        bit_registers = {}  # Accumulate bits per register

        for seg, entry in zip(self.segments, self.value_entries):
            val_str = entry.get().strip()
            if not val_str:
                continue

            try:
                if seg['is_bit']:
                    # Accumulate bit values per register
                    reg_addr = str(seg['bit_register'])
                    if reg_addr not in bit_registers:
                        bit_registers[reg_addr] = 0
                    if int(val_str):
                        bit_registers[reg_addr] |= (1 << seg['bit_number'])
                elif seg['method'] in FLOAT_METHODS:
                    for addr, val in pack_float(val_str, seg['registers']).items():
                        registers[addr] = f"0x{val:04X}"
                elif seg['method'] in UINT32_METHODS:
                    for addr, val in pack_uint32(val_str, seg['registers']).items():
                        registers[addr] = f"0x{val:04X}"
                else:
                    val = int(float(val_str))
                    registers[str(seg['registers'][0])] = f"0x{val & 0xFFFF:04X}"
            except (ValueError, TypeError) as e:
                messagebox.showerror("Invalid Value", f"Bad value for '{seg['name']}': {val_str}\n{e}")
                return

        # Merge bit registers
        for addr, val in bit_registers.items():
            registers[addr] = f"0x{val:04X}"

        # Save
        filepath = filedialog.asksaveasfilename(
            title="Save Defaults",
            initialdir=os.path.join(os.path.dirname(__file__), 'defaults'),
            defaultextension=".json",
            filetypes=[("JSON files", "*.json")])
        if not filepath:
            return

        with open(filepath, 'w') as f:
            json.dump({"registers": registers}, f, indent=2)

        messagebox.showinfo("Saved", f"Defaults saved to:\n{filepath}")

    def _load_defaults(self):
        if not self.segments:
            messagebox.showwarning("No Template", "Open a template first.")
            return

        filepath = filedialog.askopenfilename(
            title="Load Defaults",
            initialdir=os.path.join(os.path.dirname(__file__), 'defaults'),
            filetypes=[("JSON files", "*.json")])
        if not filepath:
            return

        with open(filepath) as f:
            data = json.load(f)

        reg_values = data.get("registers", data)

        # Populate entries from loaded values
        for seg, entry in zip(self.segments, self.value_entries):
            entry.delete(0, tk.END)
            regs = seg['registers']

            if seg['is_bit']:
                reg_addr = str(seg['bit_register'])
                raw = reg_values.get(reg_addr)
                if raw is not None:
                    raw_int = int(raw, 16) if isinstance(raw, str) else int(raw)
                    bit_val = 1 if (raw_int & (1 << seg['bit_number'])) else 0
                    entry.insert(0, str(bit_val))
            elif seg['method'] in FLOAT_METHODS and len(regs) >= 2:
                r0 = reg_values.get(str(regs[0]))
                r1 = reg_values.get(str(regs[1]))
                if r0 is not None and r1 is not None:
                    v0 = int(r0, 16) if isinstance(r0, str) else int(r0)
                    v1 = int(r1, 16) if isinstance(r1, str) else int(r1)
                    packed = struct.pack('>HH', v0, v1)
                    val = struct.unpack('>f', packed)[0]
                    entry.insert(0, f"{val:.2f}")
            elif seg['method'] in UINT32_METHODS and len(regs) >= 2:
                r0 = reg_values.get(str(regs[0]))
                r1 = reg_values.get(str(regs[1]))
                if r0 is not None and r1 is not None:
                    v0 = int(r0, 16) if isinstance(r0, str) else int(r0)
                    v1 = int(r1, 16) if isinstance(r1, str) else int(r1)
                    val = (v0 << 16) | v1
                    entry.insert(0, str(val))
            else:
                raw = reg_values.get(str(regs[0]))
                if raw is not None:
                    val = int(raw, 16) if isinstance(raw, str) else int(raw)
                    entry.insert(0, str(val))

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    DefaultsEditorGUI().run()
