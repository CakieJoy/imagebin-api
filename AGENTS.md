# AGENTS.md

FastAPI image/file hosting API. Single flat package, no build step, no typecheck. Entrypoint `main.py` → `main:app`, served with `uvicorn main:app` (1 worker). Python 3.11 in Docker; code needs ≥3.10. `authv1.py` + `auth/` (`auth.v2_*`) hold auth; `app_config.py` config; `upload.py` / `delete.py` / `get_images.py` handlers; `key_func.py` rate-limit key. No existing `CLAUDE.md`/`opencode.json`.

## Commands

Canonical test path is **Docker**, not bare pytest: app hardcodes `/app/data`, and `Tests/entrypoint_test.sh` seeds `/app/data/config.yaml` + `templates/404.html`, chowns `/app` to `imagebin`, then runs `exec gosu imagebin python -m pytest`. The script **ignores extra args** passed to `docker run`.

```sh
docker build -f ./Tests/toto.dockerfile --build-arg APP_VERSION=toto -t imagebin-api:test-toto .
docker run --rm imagebin-api:test-toto                 # full suite (29 tests)
```

Single test inside the image (replace entrypoint; `Tests/entrypoint_test.sh` always runs full pytest):

```sh
docker run --rm --entrypoint sh imagebin-api:test-toto -c \
  "chown -R imagebin:imagebin /app && cd /app && gosu imagebin python -m pytest Tests/upload_test.py::test_upload_image_success"
```

Bare `python -m pytest` from repo root also works if `requirements.txt` + `pytest` are installed and `/app/data` exists (writable, with `config.yaml`, `templates/404.html`, upload dir). Note: repo `data/` ≠ `/app/data`; in Docker the repo is `COPY`ed to `/app`. `python -m pytest Tests/...` from `/app`. No pytest config; default discovery finds **`Tests/*_test.py`** (`Tests/` capital T; files are `*_test.py`, not `test_*.py`). `Tests/conftest.py`: `clear_rate_limit` autouse resets `limiter._storage`; fixtures `img_id` (v1 upload), `new_key` (v2 key, permission `rwa`). `Tests/entrypoint_test.sh`, `Tests/toto.dockerfile` are not tests. CI runs the same Docker test image (`Tests/toto.dockerfile`).

Lint: **`ruff check`** (CI pins ruff 0.16.0; config in `pyproject.toml`, no `[project]`; select `E,F,B,I`, ignore `E501`; no formatter, no custom isort config). Running app locally needs `/app/data` + `/app` writable; Docker entrypoint `entrypoint.sh` handles that (`gosu`, port 8000).

## Hardcoded aoo data with `DATA_DIR` env var, default `/app/data`

- `config.yaml` at `/app/data/config.yaml` (re-read from disk on every `check_in_config` call; reloaded via `POST /api/v2/reload_config` or `/v1/reload_config`).
- SQLite `/app/data/api_keys.db`, `PRAGMA journal_mode=WAL`, `timeout=5`, table `api_keys(uid INTEGER PK AUTOINCREMENT, api_key TEXT, permissions TEXT)`. No migrations. `CREATE TABLE IF NOT EXISTS`.
- Jinja 404 template `/app/data/templates/404.html`; uploads `/app/data/<UPLOAD_FOLDER>`; served statically, no auth, at `URL_PREFIX`; generated URL `http://{DOMAIN}{URL_PREFIX}/{image_id}` (always `http`). `main.py` `app.mount(config.IMAGE_URL_PREFIX, ...)` runs once at import; uploads dir created at import.
- Repo `data/config.yaml` + `data/templates/404.html` ship in the image (`COPY . .`); `entrypoint.sh` copies `templates/config.template.yaml` → `/app/data/config.yaml` and `templates/404.template.html` → `/app/data/templates/404.html` only if missing. Repo `data/config.yaml` has `.txt` in `supported_extensions` and no `debug:` section; `templates/config.template.yaml` has `debug.DISABLE_RATE_LIMIT`. In Docker, `/app/data` ends up root-owned then `chown -R imagebin:imagebin /app`. (`.gitignore`: `/data/images/`, `*/images`.)

## Config (`/app/data/config.yaml`)

```yaml
settings: { API_KEY, DOMAIN, URL_PREFIX, UPLOAD_FOLDER, DISABLE_DOCS, BEHIND_PROXY }
supported_extensions: [ ".jpg", ... ]   # top-level key, NOT settings
debug: { DISABLE_RATE_LIMIT: false }
```

Missing keys → printed warning + built-in defaults (`UPLOAD_FOLDER=images`, `DOMAIN=localhost:8000`, `API_KEY=my_very_very_secret_api_key`, `URL_PREFIX=/images`, `supported_extensions=[.jpg,.jpeg,.png,.gif]`, `DISABLE_DOCS=true`, `BEHIND_PROXY=true`, `DISABLE_RATE_LIMIT=false`). Defaults differ from shipped files. **Reloadable:** `DOMAIN`, `BEHIND_PROXY`, `supported_extensions`, `UPLOAD_FOLDER` (value re-read for upload/delete/list, but **not** for static serving and new dirs aren't created at `/app/data/<UPLOAD_FOLDER>`), **not reloadable in effect:** `URL_PREFIX`, `DISABLE_DOCS`, `DISABLE_RATE_LIMIT` (re-read into `config` but `Limiter.enabled` is fixed at startup; static mount built once), `API_KEY` (see below). `reload_config` returns `{"status":"200",...}`; v2 `/api/v2/reload_config` returns **null**. Reload permission is `reload-config`.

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

- Flat root modules; tests `Tests/`. `app_config` globals `reload_config()` called at import. `app_config.check_in_config` opens `/app/data/config.yaml` each call; `reload_config` rebinds `global`s.
- Docker `python:3.11-slim`, `gosu imagebin`, `entrypoint.sh`, `EXPOSE 8000`, uvicorn `--workers 1 --loop uvloop --http httptools --no-access-log --limit-concurrency 1000 --timeout-keep-alive 10`, `APP_VERSION` build arg, `data/` copied to `/app/data`. `Tests/` uses own `Tests/toto.dockerfile`.
- CI (`.github/workflows`): `ci.yml` push main/master = test image + ruff 0.16.0 + build; `toto-build.yml` PRs = same tests + prod image; `cd.yml` manual `workflow_dispatch` retags `-rc`→prod + `latest`; dependabot weekly pip. PR template `.github/PULL_REQUEST_TEMPLATE.md` (`Closes #`, Summary/Changes, default **merge commit**, squash on request).
- `pyproject.toml` only `[tool.ruff]`. `requirements.txt` pinned; `uvicorn`, `fastapi`, `slowapi`, `limits`, `PyYAML`, `Jinja2`, `python-multipart`, `httpx`, `pytest`, `uvloop`, `httptools`, `bcrypt`. No `pytest` ini. `bcrypt` pinned but not imported anywhere.
