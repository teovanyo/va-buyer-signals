#!/bin/sh
set -e
mkdir -p /root/.treg /data /app
if [ -n "$TREG_CONFIG_JSON" ]; then
  printf '%s' "$TREG_CONFIG_JSON" > /root/.treg/config.json
else
  printf '%s' "{\"base_url\":\"https://treg.to\",\"token\":\"$TREG_TOKEN\",\"email\":\"$TREG_EMAIL\",\"active_org\":\"${TREG_ORG:-my-team-1563}\",\"identity\":${TREG_IDENTITY:-true}}" > /root/.treg/config.json
fi
exec python3 /app/loop.py
