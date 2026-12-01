# AGENTS.md

FastAPI image/file hosting API. Single flat package, no build step, no typecheck. Entrypoint `main.py` → `main:app`, served with `uvicorn main:app` (1 worker). Python 3.11 in Docker; code needs ≥3.10. `authv1.py` + `auth/` (`auth.v2_*`) hold auth; `app_config.py` config; `upload.py` / `delete.py` / `get_images.py` handlers; `key_func.py` rate-limit key. No existing `CLAUDE.md`/`opencode.json`.

## Commands

Canonical test path is **Docker**, not bare pytest: `DATA_DIR` defaults to `/app/data/`, and `Tests/entrypoint_test.sh` seeds `$DATA_DIR/config.yaml` + `$DATA_DIR/templates/404.html`, chowns `/app` to `imagebin`, then runs `exec gosu imagebin python -m pytest`. The script **ignores extra args** passed to `docker run`.

```sh
docker build -f ./Tests/toto.dockerfile --build-arg APP_VERSION=toto -t imagebin-api:test-toto .
docker run --rm imagebin-api:test-toto                 # full suite (29 tests)
```

Single test inside the image (replace entrypoint; `Tests/entrypoint_test.sh` always runs full pytest):

```sh
docker run --rm --entrypoint sh imagebin-api:test-toto -c \
  "chown -R imagebin:imagebin /app && cd /app && gosu imagebin python -m pytest Tests/upload_test.py::test_upload_image_success"
```

Bare `python -m pytest` from repo root also works if `requirements.txt` + `pytest` are installed and `DATA_DIR` (`/app/data/` by default, or a `DATA_DIR` env value) is writable with `config.yaml`, `templates/404.html`, upload dir, and `api_keys.db`; `app_config` creates `DATA_DIR` and `main.py` creates the upload dir if missing. Note: repo `data/` ≠ `/app/data` unless `DATA_DIR` points there; in Docker the repo is `COPY`ed to `/app`, so repo `data/` is `/app/data/`. `python -m pytest Tests/...` from `/app`. No pytest config; default discovery finds **`Tests/*_test.py`** (`Tests/` capital T; files are `*_test.py`, not `test_*.py`). `Tests/conftest.py`: `clear_rate_limit` autouse resets `limiter._storage`; fixtures `img_id` (v1 upload), `new_key` (v2 key, permission `rwa`). `Tests/entrypoint_test.sh`, `Tests/toto.dockerfile` are not tests. CI runs the same Docker test image (`Tests/toto.dockerfile`).

Lint: **`ruff check`** (CI pins ruff 0.16.0; config in `pyproject.toml`, no `[project]`; select `E,F,B,I`, ignore `E501`; no formatter, no custom isort config). Running app locally needs `DATA_DIR` (`/app/data/` by default) + `/app` writable; Docker entrypoint `entrypoint.sh` handles `DATA_DIR`, seeding, permissions, and `gosu`, port 8000.

## Data directory with `DATA_DIR` env var

`app_config.py` reads `DATA_DIR` once at import: `DATA_DIR = os.environ.get("DATA_DIR", "/app/data/")`. `DATA_DIR` is not re-read by `reload_config()` and is not reloadable. `/app/data/` is the default; `/app/data` also works because paths are `os.path.join`ed for `CONFIG_FILE`, `APIKEYDB_FILE`, `TEMPLATES_DIR`, `get_images.py`, and SQLite. `app_config.os.makedirs(DATA_DIR, exist_ok=True)` creates `DATA_DIR`. Derived paths are `CONFIG_FILE = os.path.join(DATA_DIR, "config.yaml")`, `APIKEYDB_FILE = os.path.join(DATA_DIR, "api_keys.db")`, `TEMPLATES_DIR = os.path.join(DATA_DIR, "templates")`; uploads are `DATA_DIR` + `UPLOAD_FOLDER`. `DATA_DIR` is a filesystem root, not a URL prefix.

- `config.yaml` at `$DATA_DIR/config.yaml` (`CONFIG_FILE`; re-read from disk on every `check_in_config` call; reloaded via `POST /api/v2/reload_config` or `/v1/reload_config`). `app_config` `os.makedirs(DATA_DIR, exist_ok=True)` does **not** create `config.yaml`; `entrypoint.sh` / `Tests/entrypoint_test.sh` seed it from `templates/config.template.yaml` only if missing.
- SQLite `$DATA_DIR/api_keys.db` (`APIKEYDB_FILE`), `PRAGMA journal_mode=WAL`, `timeout=5`, table `api_keys(uid INTEGER PK AUTOINCREMENT, api_key TEXT, permissions TEXT)`. No migrations. `CREATE TABLE IF NOT EXISTS`. SQLite creates `api_keys.db`, but `DATA_DIR` must exist. AuthV2 `app_config` path must match `APIKEYDB_FILE`.
- Jinja 404 template `$DATA_DIR/templates/404.html` (`TEMPLATES_DIR`); `app_config` does not create `templates/404.html`; `entrypoint.sh` seeds `$DATA_DIR/templates/404.html` from `templates/404.template.html` only if missing. Uploads `$DATA_DIR/<UPLOAD_FOLDER>`; `main.py` `os.makedirs(config.DATA_DIR + config.UPLOAD_FOLDER, exist_ok=True)`, `app.mount(config.IMAGE_URL_PREFIX, StaticFiles(directory=config.DATA_DIR + config.UPLOAD_FOLDER), name="images")`, `app.mount` once at import; uploads dir created at import. `get_images.py` uses `os.path.join(config.DATA_DIR, config.UPLOAD_FOLDER)`; `upload.py` / `delete.py` use `os.path.join(config.DATA_DIR + config.UPLOAD_FOLDER, image_id)`. Served statically, no auth, at `URL_PREFIX`; generated URL `http://{DOMAIN}{URL_PREFIX}/{image_id}` (always `http`). No `upload_dir()` helper.
- `UPLOAD_FOLDER` is relative under `DATA_DIR`, default `images`; it is reloadable, but current `DATA_DIR + UPLOAD_FOLDER` joining requires `DATA_DIR` to end in `/`; use a `DATA_DIR` value ending in `/` until code uses `os.path.join`. `app_config.os.makedirs(DATA_DIR...)` creates `DATA_DIR`, `main.os.makedirs(..., exist_ok=True)` creates uploads; `app.mount` runs after `main.os.makedirs`; reloading `UPLOAD_FOLDER` does not remount `StaticFiles`, create new dirs, or change `DATA_DIR`.
- Repo `data/config.yaml` + `data/templates/404.html` ship in the image (`COPY . .`); `entrypoint.sh` reads `DATA_DIR="${DATA_DIR:-/app/data/}"`, strips trailing slashes into `DATA_ROOT` (used for all shell paths) and re-exports `DATA_DIR` as `DATA_ROOT` + one `/` (required by the `DATA_DIR + UPLOAD_FOLDER` joining), creates `"$DATA_ROOT" "$DATA_ROOT/templates"` only when a default file is missing, then `cp /app/templates/config.template.yaml "$DATA_ROOT/config.yaml"` and `cp /app/templates/404.template.html "$DATA_ROOT/templates/404.html"` only if missing; shell vars are quoted, a failed create/copy exits with a SELinux/bind-mount hint (`die`), and `Tests/entrypoint_test.sh` mirrors the same block. Repo `data/config.yaml` has `.txt` in `supported_extensions` and no `debug:` section; `templates/config.template.yaml` has `debug.DISABLE_RATE_LIMIT`. In Docker, `$DATA_DIR` ends up root-owned then `chown -R imagebin:imagebin /app $DATA_DIR`. `Dockerfile` `ENV DATA_DIR=/app/data/`, `Tests/toto.dockerfile` `ENV DATA_DIR=/app/data/`. (`.gitignore`: `/data/images/`, `*/images`.)

## Config (`$DATA_DIR/config.yaml`)

```yaml
settings: { API_KEY, DOMAIN, URL_PREFIX, UPLOAD_FOLDER, DISABLE_DOCS, BEHIND_PROXY }
supported_extensions: [ ".jpg", ... ]   # top-level key, NOT settings
debug: { DISABLE_RATE_LIMIT: false }
```

Missing keys → printed warning + built-in defaults (`UPLOAD_FOLDER=images`, `DOMAIN=localhost:8000`, `API_KEY=my_very_very_secret_api_key`, `URL_PREFIX=/images`, `supported_extensions=[.jpg,.jpeg,.png,.gif]`, `DISABLE_DOCS=true`, `BEHIND_PROXY=true`, `DISABLE_RATE_LIMIT=false`). Defaults differ from shipped files. **Reloadable:** `DOMAIN`, `BEHIND_PROXY`, `supported_extensions`, `UPLOAD_FOLDER` (value re-read for upload/delete/list, but **not** for static serving and new dirs aren't created at `$DATA_DIR/<UPLOAD_FOLDER>`), **not reloadable in effect:** `URL_PREFIX`, `DISABLE_DOCS`, `DISABLE_RATE_LIMIT` (re-read into `config` but `Limiter.enabled` is fixed at startup; static mount built once), `API_KEY` (see below), `DATA_DIR` (read once at import; not re-read by `reload_config`, not remounted). `reload_config` returns `{"status":"200",...}`; v2 `/api/v2/reload_config` returns **null**. Reload permission is `reload-config`.

## Auth (header `x-api-key`, `X-API-KEY`)

**AuthV1 (deprecated, still mounted):** `/v1/upload`, `/v1/delete`, `/v1/get-images`, `/v1/reload_config`. Key = `settings.API_KEY`, sha256-compared with `secrets.compare_digest`. **Read once at import in `authv1.py`, hashed once**; `app_config.RAW_API_KEY` is `del`eted then restored by `reload_config`, but v1 key change needs process restart. V1 upload adds `message`, v1 delete adds `warning`, and filtered v1 get-images adds `message` saying APIv1 is deprecated. Conftest uses v1 key `my_very_very_secret_api_key`. Requires `python-multipart`.

**AuthV2 (`auth/`, README documents only v2):** `/api/v2/*`. Key format **`<uid>.<key>`**; `key_part` sha256-hex stored in `api_keys.api_key`; `uid` selects row. 400 if no `.`, 401 unknown uid/key, 403 missing permission. Permissions: `upload`, `delete`, `list`, `create-key`, `delete-key`, `reload-config`, `update-permissions`, `*` wildcard; `*` bypasses; matching is **substring** `req_permission in permissions[0]`, not comma-token. Permission names match README; `*` extra. `POST /api/v2/create-api-key?new_key_permissions=...` (query params `new_key_permissions`, `entry_key`, `new_permissions`, `image_id`, `extension`, upload field `image`); generated key `secrets.token_hex(32)`. On **first start with empty DB**, seeds sha256(`very_secret_key_100_real`), permissions `*`, uid=1. Working key is **`1.very_secret_key_100_real`** (used by tests); the log line `Generated default API key: {uid}.{key}` prints `(1,).very_secret_key_100_real` (tuple, **not** a usable key) — bug; README says key is in logs. Deleting `/api/v2/delete-api-key` deletes by uid only. `reload_config_authv2` isn't a route; `/api/v2/reload_config` passes `security` into its `req_permision` param (typo `req_permision`, harmless); permission already checked by `Check_API_key_AuthV2`.

**Rate limiting (slowapi):** `@limiter.limit("5/minute")` on every endpoint; `Limiter(key_func=key_func, enabled=not DISABLE_RATE_LIMIT)`. Key = sha256(`x-api-key`) else, when `BEHIND_PROXY`, `CF-Connecting-IP` then `X-Forwarded-For`, else remote addr. `key_func.py`: `X-Forwarded-For` → `split(",")[-2].strip()`. 429 via `_rate_limit_exceeded_handler`. Disable with `debug.DISABLE_RATE_LIMIT: true` (+restart). Tests reset `limiter._storage`.

## Routes / behavior gotchas

- **`POST /api/v2/reload_config`** (underscore); `POST /v1/reload_config`. **README is stale:** it says `/api/v2/reload-config`, `ALLOWED_EXTENSIONS`, top-level `URL_PREFIX`, and key is in logs; trust code. README `reload-config` permission + `/api/v2/reload_config` permission-list entry are correct. v1 endpoints aren't in README.
- Upload `POST /api/v2/upload` (also `/v1/upload`): multipart `image`, `image_id = uuid4 + original extension`, stored **raw/unencrypted**, extension check `os.path.splitext(...)[1] in SUPPORTED_EXTENSIONS` — **case-sensitive**, no content sniffing, no size limit; 400 `{"detail":{"message":"Unsupported file type","supported_extensions":...}}`. README `ALLOWED_EXTENSIONS` stale.
- `GET /api/v2/get-images[?extension=]`, `DELETE /api/v2/delete?image_id=` (v1 `/v1/delete`); delete removes the file; 404 if list empty / file missing. `GET` images list vs static `URL_PREFIX`.
- Custom `@app.exception_handler(404)`: HTML `404.html` if `Accept` contains `text/html`, else `{"detail":"Not Found anything"}`. `/docs` `/redoc` unless `DISABLE_DOCS`. `app.state.limiter`.
- V1 `POST /v1/reload_config` returns message; v1 key not refreshed on reload.

## Layout / ops

- Flat root modules; tests `Tests/`. `app_config` globals `reload_config()` called at import. `app_config.check_in_config` opens `CONFIG_FILE` (`$DATA_DIR/config.yaml`, `/app/data/config.yaml` by default) each call; `reload_config` rebinds `global`s. `DATA_DIR` `app_config.os.makedirs(..., exist_ok=True)`; `main.py` `os.makedirs(config.DATA_DIR + config.UPLOAD_FOLDER, exist_ok=True)`.
- Docker `python:3.11-slim`, `gosu imagebin`, `entrypoint.sh`, `EXPOSE 8000`, uvicorn `--workers 1 --loop uvloop --http httptools --no-access-log --limit-concurrency 1000 --timeout-keep-alive 10`, `APP_VERSION` build arg, `data/` copied to `/app/data`, `ENV DATA_DIR=/app/data/`. `Tests/` uses own `Tests/toto.dockerfile`.
- CI (`.github/workflows`): `ci.yml` push main/master = test image + ruff 0.16.0 + build; `toto-build.yml` PRs = same tests + prod image; `cd.yml` manual `workflow_dispatch` retags `-rc`→prod + `latest`; dependabot weekly pip. PR template `.github/PULL_REQUEST_TEMPLATE.md` (`Closes #`, Summary/Changes, default **merge commit**, squash on request).
- `pyproject.toml` only `[tool.ruff]`. `requirements.txt` pinned; `uvicorn`, `fastapi`, `slowapi`, `limits`, `PyYAML`, `Jinja2`, `python-multipart`, `httpx`, `pytest`, `uvloop`, `httptools`, `bcrypt`. No `pytest` ini. `bcrypt` pinned but not imported anywhere.
