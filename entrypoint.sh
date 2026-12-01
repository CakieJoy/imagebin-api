#!/bin/sh
set -e

DATA_DIR="${DATA_DIR:-/app/data/}"
# The app joins paths as DATA_DIR + UPLOAD_FOLDER, so DATA_DIR keeps exactly one
# trailing slash; shell paths use DATA_ROOT, which has none.
while [ "${DATA_DIR%/}" != "$DATA_DIR" ]; do
  DATA_DIR="${DATA_DIR%/}"
done
DATA_ROOT="${DATA_DIR:-/}"
DATA_DIR="${DATA_ROOT%/}/"

die() {
  echo "[ERROR] $*" >&2
  echo "[ERROR] If DATA_DIR is a bind mount, give the container write access and relabel it" >&2
  echo "[ERROR] (docker: -v /host/data:/app/data:z, or :Z for a private dir; podman: :z / --security-opt label=disable)." >&2
  exit 1
}

# Only touch the filesystem when a default file actually needs seeding, so a
# pre-seeded (or read-only) data dir needs no write access at startup.
if [ ! -f "$DATA_ROOT/config.yaml" ] || [ ! -f "$DATA_ROOT/templates/404.html" ]; then
  mkdir -p "$DATA_ROOT" "$DATA_ROOT/templates" || die "Cannot create $DATA_ROOT"
fi

echo "[INFO] Checking config file existing"
if [ ! -f "$DATA_ROOT/config.yaml" ]; then
  echo "[WARN] Config file not found, copying default config..."
  cp /app/templates/config.template.yaml "$DATA_ROOT/config.yaml" || die "Cannot write $DATA_ROOT/config.yaml"
else
  echo "[INFO] Config file found, skipping copy."
fi

echo "[INFO] Checking 404.html file existing"
if [ ! -f "$DATA_ROOT/templates/404.html" ]; then
  echo "[WARN] 404.html file not found, copying default..."
  cp /app/templates/404.template.html "$DATA_ROOT/templates/404.html" || die "Cannot write $DATA_ROOT/templates/404.html"
else
  echo "[INFO] 404.html file found, skipping copy."
fi

echo "[INFO] Fixing permissions for imagebin user..."
chown -R imagebin:imagebin /app "$DATA_ROOT"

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