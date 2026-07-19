#!/usr/bin/env python3
"""Thin REST API wrapper for pymodbus 3.x simulator register updates."""
import json
import struct
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)
SIMULATOR_URL = "http://127.0.0.1:8081/restapi/registers"


def parse_value(val):
    """Parse int or hex string value to integer."""
    if isinstance(val, int):
        return val
    if isinstance(val, str):
        return int(val, 0)  # handles "0x1234", "1234", "0b1010"
    raise ValueError(f"Unsupported value type: {type(val)}")


def float_to_registers(value):
    """Convert float to two 16-bit registers (big-endian word order)."""
    packed = struct.pack('>f', value)
    high = struct.unpack('>H', packed[0:2])[0]
    low = struct.unpack('>H', packed[2:4])[0]
    return high, low


def set_raw_register(address, value):
    """Set a single raw register via pymodbus REST API."""
    resp = requests.post(SIMULATOR_URL, json={
        "submit": "Set",
        "register": address,
        "value": value,
    })
    return resp.json()


@app.route("/register/<int:address>", methods=["GET"])
def get_register(address):
    resp = requests.post(SIMULATOR_URL, json={
        "submit": "Register",
        "range_start": address,
        "range_end": address,
    })
    data = resp.json()
    if data.get("result") != "ok" or not data.get("register_rows"):
        return jsonify({"error": "register not found"}), 404
    row = data["register_rows"][0]
    val = int(row["value"])
    return jsonify({"address": address, "value": val, "hex": f"0x{val:04X}"})


@app.route("/register/<int:address>", methods=["PUT"])
def set_register(address):
    body = request.get_json(force=True)
    try:
        val = parse_value(body["value"])
    except (KeyError, ValueError) as e:
        return jsonify({"error": str(e)}), 400

    data = set_raw_register(address, val)
    if data.get("result") != "ok":
        return jsonify({"error": data.get("error", "unknown")}), 500
    return jsonify({"address": address, "value": val, "hex": f"0x{val:04X}"})


@app.route("/float32/<int:address>", methods=["PUT"])
def set_float32(address):
    """Set a float32 value across two consecutive registers."""
    body = request.get_json(force=True)
    try:
        value = float(body["value"])
    except (KeyError, ValueError, TypeError) as e:
        return jsonify({"error": str(e)}), 400

    high, low = float_to_registers(value)
    r1 = set_raw_register(address, high)
    r2 = set_raw_register(address + 1, low)

    if r1.get("result") != "ok" or r2.get("result") != "ok":
        return jsonify({"error": "failed to set registers"}), 500
    return jsonify({"address": address, "value": value,
                    "registers": {address: f"0x{high:04X}", address + 1: f"0x{low:04X}"}})


@app.route("/float32/<int:address>", methods=["GET"])
def get_float32(address):
    """Read a float32 value from two consecutive registers."""
    resp = requests.post(SIMULATOR_URL, json={
        "submit": "Register",
        "range_start": address,
        "range_end": address + 1,
    })
    data = resp.json()
    if data.get("result") != "ok" or len(data.get("register_rows", [])) < 2:
        return jsonify({"error": "registers not found"}), 404
    high = int(data["register_rows"][0]["value"])
    low = int(data["register_rows"][1]["value"])
    packed = struct.pack('>HH', high, low)
    value = struct.unpack('>f', packed)[0]
    return jsonify({"address": address, "value": round(value, 4),
                    "registers": {address: f"0x{high:04X}", address + 1: f"0x{low:04X}"}})


@app.route("/bulk", methods=["PUT"])
def set_bulk():
    """Set multiple registers at once. Supports uint16 and float32.
    Body: {"registers": [{"address": 171, "value": 125.5, "type": "float32"},
                          {"address": 255, "value": 60, "type": "uint16"}]}
    """
    body = request.get_json(force=True)
    results = []
    for entry in body.get("registers", []):
        addr = entry["address"]
        val = entry["value"]
        dtype = entry.get("type", "uint16")

        if dtype == "float32":
            high, low = float_to_registers(float(val))
            set_raw_register(addr, high)
            set_raw_register(addr + 1, low)
            results.append({"address": addr, "value": val, "type": "float32"})
        else:
            set_raw_register(addr, parse_value(val))
            results.append({"address": addr, "value": val, "type": "uint16"})

    return jsonify({"result": "ok", "count": len(results), "registers": results})


@app.route("/registers", methods=["GET"])
def get_registers():
    """Get a range of registers. Query params: start, end."""
    start = request.args.get("start", 0, type=int)
    end = request.args.get("end", start, type=int)
    resp = requests.post(SIMULATOR_URL, json={
        "submit": "Register",
        "range_start": start,
        "range_end": end,
    })
    data = resp.json()
    if data.get("result") != "ok":
        return jsonify({"error": "failed to read"}), 500
    rows = [{"address": int(r["index"]), "value": int(r["value"]),
             "hex": f"0x{int(r['value']):04X}"} for r in data.get("register_rows", [])]
    return jsonify({"registers": rows})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
