#!/bin/sh
set -e

DATA_DIR="${DATA_DIR:-/app/data/}"

chown -R imagebin:imagebin /app $DATA_DIR

gosu imagebin python3 init_defaults.py


echo "[INFO] Fixing permissions for imagebin user..."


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