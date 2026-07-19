#!/bin/bash
set -e

TEMPLATE_FILE="${TEMPLATE_FILE:-/app/templates/default.json}"
DEFAULTS_FILE="${DEFAULTS_FILE:-}"
CONFIG_FILE="/tmp/simulator_config.json"
DEVICE_ID="${DEVICE_ID:-1}"

echo "=== Modbus Device Simulator ==="
echo "Template: $TEMPLATE_FILE"
echo "Defaults: ${DEFAULTS_FILE:-none}"
echo "Device ID: $DEVICE_ID"

# Convert template to pymodbus config
if [ -n "$DEFAULTS_FILE" ] && [ -f "$DEFAULTS_FILE" ]; then
    python3 /app/convert_template.py "$TEMPLATE_FILE" "$DEFAULTS_FILE" "$CONFIG_FILE" "$DEVICE_ID"
else
    python3 /app/convert_template.py "$TEMPLATE_FILE" "" "$CONFIG_FILE" "$DEVICE_ID"
fi

echo "Starting pymodbus simulator on port 502 (HTTP on 8081)..."
pymodbus.simulator --json_file "$CONFIG_FILE" --modbus_server server --modbus_device device --http_port 8081 &
SIMULATOR_PID=$!

# Wait for simulator to be ready
sleep 2

echo "Starting REST API on port 8080..."
python3 /app/api.py &
API_PID=$!

echo "=== Ready ==="
echo "  Modbus TCP: port 502"
echo "  REST API:   port 8080"
echo "  PyModbus UI: port 8081"

# Wait for either process to exit
wait -n $SIMULATOR_PID $API_PID
kill $SIMULATOR_PID $API_PID 2>/dev/null || true
