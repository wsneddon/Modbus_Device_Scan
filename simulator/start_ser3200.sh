#!/bin/bash
cd "$(dirname "$0")"

TEMPLATE_FILE=/app/templates/Cyber_Sciences_Inc_SER_3200_OPTDC_Critical_USB_9_PDC_4_ATS_SER1_live.json \
DEFAULTS_FILE=/app/defaults/ser3200_defaults.json \
docker compose up -d --force-recreate

echo ""
echo "=== Cyber Sciences SER 3200 simulator is listening on port 502 ==="
echo "Change values with curl commands:"
echo "  curl -X PUT http://192.168.127.201:8080/register/255 -d '{\"value\": 60}'"
echo "  curl -X PUT http://192.168.127.201:8080/float32/194 -d '{\"value\": 480.0}'"
echo "  curl http://192.168.127.201:8080/registers?start=193&end=198"
