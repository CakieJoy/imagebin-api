#!/bin/sh
set -e

DATA_DIR="${DATA_DIR:-/app/data/}"

echo "[INFO] Checking config file existing"
if [ ! -f "$DATA_DIR/config.yaml" ]; then
  echo "[WARN] Config file not found, copying default config..."
  cp /app/templates/config.template.yaml $DATA_DIR/config.yaml
else
  echo "[INFO] Config file found, skipping copy."
fi

echo "[INFO] Checking 404.html file existing"
if [ ! -f "$DATA_DIR/templates/404.html" ]; then
  echo "[WARN] 404.html file not found, copying default..."
  mkdir -p $DATA_DIR/templates
  cp /app/templates/404.template.html $DATA_DIR/templates/404.html
else
  echo "[INFO] 404.html file found, skipping copy."
fi

echo "[INFO] Fixing permissions for imagebin user..."
chown -R imagebin:imagebin /app $DATA_DIR

echo "[INFO] Starting API"
exec gosu imagebin uvicorn main:app \
  --host 0.0.0.0 \
  --port 8000 \
  --workers 1 \
  --loop uvloop \
  --http httptools \
  --no-access-log \
  --limit-concurrency 1000 \
  --timeout-keep-alive 10