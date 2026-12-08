#!/bin/sh
set -e
mkdir -p /root/.treg /data /app
printf '%s' "{\"base_url\":\"https://treg.to\",\"token\":\"$TREG_TOKEN\",\"email\":\"$TREG_EMAIL\",\"active_org\":\"${TREG_ORG:-my-team-1563}\",\"identity\":${TREG_IDENTITY:-true}}" > /root/.treg/config.json
exec python3 /app/loop.py
