#!/bin/bash
cd "$(dirname "$0")"

TEMPLATE_FILE=/app/templates/ABB_Ekip_live.json \
DEFAULTS_FILE=/app/defaults/ekip_defaults.json \
docker compose up -d --force-recreate

echo ""
echo "=== ABB Ekip simulator is listening on port 502 ==="
echo "Change values with curl commands:"
echo "  curl -X PUT http://192.168.127.201:8080/register/255 -d '{\"value\": 60}'"
echo "  curl -X PUT http://192.168.127.201:8080/float32/194 -d '{\"value\": 480.0}'"
echo "  curl http://192.168.127.201:8080/registers?start=193&end=198"
