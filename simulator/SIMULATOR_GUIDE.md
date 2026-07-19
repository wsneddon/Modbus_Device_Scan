# Modbus Simulator Usage Guide

## Prerequisites

- Docker Desktop installed and running
- Python 3.8+ with project dependencies (`pip install -r requirements.txt`)

## 1. Network Setup (macOS - one time per boot)

The simulator binds to `192.168.127.201`. On macOS, create a loopback alias:

```bash
sudo ifconfig lo0 alias 192.168.127.201
```

Verify:

```bash
ping -c 1 192.168.127.201
```

> **Note:** This alias does not persist across reboots. Re-run after restart.

## 2. Verify Docker is Running

```bash
docker info
```

If Docker is not running:

```bash
open -a Docker
```

## 3. Create Default Values for a Device

Use the defaults editor GUI to create register values for a device template:

```bash
python simulator/defaults_editor.py
```

**Workflow:**
1. Click **Open Template** → select a `_live.json` template from `templates/`
2. The form auto-populates with all attributes, data types, and register addresses
3. Voltages are preloaded (L-L: 480.0V, L-N: 277.0V), other floats default to 0.0
4. Edit values as needed — enter human-readable numbers (e.g., `125.5` for a float, `1`/`0` for bits)
5. Click **Save Defaults** → save to `simulator/defaults/<device_name>.json`

The editor handles all register encoding automatically:
- Float values are packed as IEEE 754 and split across registers in the correct `associatedRegisterOrder`
- Bit fields are accumulated into the correct register
- uint32 values are split into high/low words

**Loading existing defaults:** Click **Load Defaults** to open a previously saved file. Values are decoded back to human-readable form for editing.

## 4. Start the Simulator

```bash
cd /Users/billsned/data/tools/Modbus_Device_Scan/simulator
```

Edit the `.env` file to configure which device to simulate:

### ABB Ekip:

```
TEMPLATE_FILE=/app/templates/ABB_Ekip_live.json
DEFAULTS_FILE=/app/defaults/ekip_defaults.json
```

### Cyber Sciences SER 3200:

```
TEMPLATE_FILE=/app/templates/Cyber_Sciences_Inc_SER_3200_OPTDC_Critical_USB_9_PDC_4_ATS_SER1_live.json
DEFAULTS_FILE=/app/defaults/ser3200_defaults.json
```

### Any other template:

```
TEMPLATE_FILE=/app/templates/Janitza_UMG509_live.json
DEFAULTS_FILE=/app/defaults/Janitza_UMG509.json
```

### Available `.env` variables:

| Variable | Default | Purpose |
|---|---|---|
| `TEMPLATE_FILE` | `/app/templates/ABB_Ekip_live.json` | Device template to simulate |
| `DEFAULTS_FILE` | *(none)* | Pre-loaded register values |
| `DEVICE_ID` | `1` | Modbus device/unit ID |

> **Note:** Paths in `.env` must be *container paths* (starting with `/app/`), not local filesystem paths. The `templates/` and `defaults/` directories are volume-mounted into the container.

### Start the container:

```bash
docker compose up -d --force-recreate
```

### Verify it's running:

```bash
docker compose logs -f
```

> **Note:** Code files (`convert_template.py`, `api.py`) are volume-mounted. No rebuild needed after code changes — just recreate the container. Rebuild only if pip dependencies change.

## 5. Run the Poller

### GUI mode:

```bash
cd /Users/billsned/data/tools/Modbus_Device_Scan
python src/modbus_device_scan/pyModbusPollDevice.py -gui -ip 192.168.127.201 -fp templates/ABB_Ekip_live.json
```

### CLI single poll:

```bash
python src/modbus_device_scan/pyModbusPollDevice.py -ip 192.168.127.201 -fp templates/ABB_Ekip_live.json -pc False
```

## 6. Testing Exception Responses

### Exception 2 — ILLEGAL_ADDRESS

Any register not defined in the template returns exception 2 automatically. To trigger it with a valid template, use the register offset:

```bash
# CLI
python src/modbus_device_scan/pyModbusPollDevice.py -ip 192.168.127.201 -fp templates/ABB_Ekip_live.json --offset -1

# GUI: set the Offset dropdown to -1 or +1
```

### Connection refused

Change the Port field in the GUI to any port other than `502`.

## 7. Changing Register Values at Runtime (REST API)

The REST API runs on port 8080 and allows changing register values while the simulator is running.

### Single uint16 register:

```bash
# Set
curl -X PUT http://192.168.127.201:8080/register/255 -d '{"value": 60}'
curl -X PUT http://192.168.127.201:8080/register/41 -d '{"value": "0x0002"}'

# Read
curl http://192.168.127.201:8080/register/255
```

### Float32 (standard big-endian register order):

The float32 endpoint writes the IEEE 754 float across two consecutive registers: high bytes at `address`, low bytes at `address+1`.

```bash
# Set 480.0 starting at register 194
curl -X PUT http://192.168.127.201:8080/float32/194 -d '{"value": 480.0}'

# Read back
curl http://192.168.127.201:8080/float32/194
```

> **⚠️ Important:** The float32 REST endpoint uses standard big-endian order (high word at given address, low word at address+1). Some templates define registers in reversed order via `associatedRegisterOrder` (e.g., `[194, 193]` means the poller reads 194 first). If your template uses reversed register order, the REST float32 endpoint will place bytes incorrectly. **For templates with non-standard register ordering, use the defaults editor or set individual registers manually:**

```bash
# Example: Voltage A-B = 480.0 for template with order [194, 193]
# 480.0 packed = 0x43F00000 → first reg (194) = 0x43F0, second reg (193) = 0x0000
curl -X PUT http://192.168.127.201:8080/register/194 -d '{"value": "0x43F0"}'
curl -X PUT http://192.168.127.201:8080/register/193 -d '{"value": "0x0000"}'
```

### Bulk load (mixed types, same big-endian caveat for floats):

```bash
curl -X PUT http://192.168.127.201:8080/bulk -d '{
  "registers": [
    {"address": 194, "value": 480.0, "type": "float32"},
    {"address": 255, "value": 60, "type": "uint16"},
    {"address": 41, "value": "0x0002", "type": "uint16"}
  ]
}'
```

### Read a range:

```bash
curl http://192.168.127.201:8080/registers?start=193&end=198
```

## 8. Defaults File Format

Defaults files live in `simulator/defaults/` and are loaded at container startup.

### Basic format:

```json
{
  "registers": {
    "194": "0x43F0",
    "193": "0x0000",
    "255": 60
  }
}
```

- Keys are register addresses (strings)
- Values are integers or hex strings (`"0x1234"`)
- For multi-register values, set each register individually
- The first register in the template's `associatedRegisterOrder` gets the first 2 bytes of the packed value

### With explicit invalid registers (optional):

```json
{
  "registers": {
    "251": "0x0244"
  },
  "invalid": [999, [990, 995]]
}
```

> **Recommendation:** Use the defaults editor (`python simulator/defaults_editor.py`) to create defaults files. It handles all encoding automatically based on the template.

## 9. Stop the Simulator

```bash
cd /Users/billsned/data/tools/Modbus_Device_Scan/simulator
docker compose down
```

## 10. Available Templates

```bash
ls templates/*_live.json
```

All templates in the `templates/` directory are volume-mounted into the container.

## Troubleshooting

| Problem | Solution |
|---|---|
| `Cannot connect to 192.168.127.201` | `sudo ifconfig lo0 alias 192.168.127.201` |
| `port is already allocated` | `docker compose down` then restart |
| `connection refused on port 502` | `docker ps` to check container is running |
| Poller returns all zeros | Use defaults editor or REST API to set values |
| `failed to fetch oauth token` | Network issue; use `--force-recreate` without `--build` |
| Wrong float values | Check template's `associatedRegisterOrder`; use defaults editor |
| Poller timeout (no response) | Verify device ID matches (default: responds to all) |
