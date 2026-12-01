# Imagebin API Documentation

Even though this API was originally designed just for photo hosting, it allows you to host any file format on the server.

---

## 1. General Rules & Authentication

It is mandatory to include authentication information in all requests sent to the API. Authentication is performed via the HTTP Header using the `x-api-key` key.

* **Auth Method:** API Key
* **Header Key:** `x-api-key`
* **Header Value:** `<API_Key in database its create a very weak key on first start check the logs>`

---

## 2. Configuration (config.yaml)

The entire operational workflow of the API is managed via the `config.yaml` file. The majority of the settings can be updated dynamically. `config.yaml` is read from `$DATA_DIR/config.yaml`; `DATA_DIR` is **not** a `config.yaml` key.

`DATA_DIR` is a separate environment variable read once at startup (`app_config.DATA_DIR = os.environ.get("DATA_DIR", "/app/data/")`). It defaults to `/app/data/`, or `/app/data`, in the Docker image; `app_config` creates `DATA_DIR` when the app starts (`os.makedirs(..., exist_ok=True)`); `entrypoint.sh` creates `$DATA_DIR` and `$DATA_DIR/templates` before seeding and normalizes `DATA_DIR` to end with exactly one `/`. `config.yaml` must exist or be seeded (`templates/config.template.yaml` → `$DATA_DIR/config.yaml`, only if missing); `templates/404.html` is seeded to `$DATA_DIR/templates/404.html`, only if missing. `DATA_DIR/<UPLOAD_FOLDER>` is created if missing. SQLite `api_keys.db` is `$DATA_DIR/api_keys.db`. `DATA_DIR` is **not reloadable** and is not re-read by `POST /api/v2/reload_config`. `UPLOAD_FOLDER` is relative under `DATA_DIR`. For a custom `DATA_DIR`, provide a writable mounted directory; on SELinux hosts a bind mount must also be relabeled (`-v /srv/imagebin/data:/app/data:z`, or `:Z` for a private dir), otherwise seeding fails with `Permission denied`. Because `main.py` / `upload.py` / `delete.py` join paths as `DATA_DIR + UPLOAD_FOLDER`, `DATA_DIR` must end in `/` (e.g. `DATA_DIR=/srv/imagebin/data/`); `entrypoint.sh` appends the trailing `/` if it is missing, and the `/app/data/` default works. `get_images.py` uses `os.path.join(DATA_DIR, UPLOAD_FOLDER)`. No `upload_dir()` helper.

Below are the parameters and their descriptions located in the `config.yaml` file:

| Parameter            | Data Type    | Description                                                                                                                                                                       |
| :------------------- | :----------- | :-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `API_KEY`            | String       | The secret key required to access the API.                                                                                                                                        |
| `DOMAIN`             | String       | The domain name or IP address where the server is hosted.                                                                                                                         |
| `URL_PREFIX`         | String       | The URL prefix for hosted files. (e.g., `images`).<br>**Note:** This parameter cannot be changed dynamically via config reload; the service must be restarted. `URL_PREFIX` is separate from `DATA_DIR`. |
| `UPLOAD_FOLDER`         | String       | The local folder name under `DATA_DIR` where files will be stored unencrypted and physically on the server. Default `images`. File names are kept exactly identical to the `image_id` in the system. `UPLOAD_FOLDER` is re-read for upload/delete/list, but static `URL_PREFIX` serving is not remounted and new directories are not created on reload. |
| `supported_extensions` | List (Array) | Top-level `config.yaml` key (not `settings`): permitted file extensions (e.g., `[.png, .jpg, .pdf]`). Matching is case-sensitive; no content sniffing. Files outside this list are rejected. Built-in default `[.jpg, .jpeg, .png, .gif]`. Shipped `data/config.yaml` also includes `.txt`; `templates/config.template.yaml` does not. |
| `DISABLE_DOCS` | Boolean | Disables /docs and /redoc (Config reload not supported)                        |
| `BEHIND_PROXY` | Boolean | Trust proxy headers for rate limiting; reloadable. Default `true`. |
| `debug.DISABLE_RATE_LIMIT` | Boolean | Disable slowapi `5/minute`; not effective on reload (`Limiter.enabled` fixed at startup); restart. Default `false`. |

---

## 3. API Endpoints

### 1. Upload Files
Used to upload a new file to the system.

* **HTTP Method:** `POST`

* **Endpoint:** `/api/v2/upload`

- **Required Permission:** `upload`

* **Headers:**
    * `x-api-key`: `<api_key>`

* **Request Body (multipart/form-data):**
    * `image` (File): The local file to be uploaded.

#### Successful response example(`200 OK`)
```json
{
    "status": "200",
    "image_id": "f4300195-e30f-436c-aa1b-998992f8f3e3.png",
    "url": "http://api.domain.tld/images/f4300195-e30f-436c-aa1b-998992f8f3e3.png"
}

```

### 2. Delete File

Permanently deletes a file hosted on the server from both the system and the disk.

- **HTTP Method:** `DELETE`
    
- **Endpoint:** `/api/v2/delete`

- **Required Permission:** `delete`
    
- **Headers:**
    
    - `x-api-key`: `<api_key>`
        
- **URL Query Parameters (Params):**
    
    - `image_id` (String / Required): The unique ID given to the file during upload that you wish to delete (including its extension, e.g., `f4300195...png`).

## Succesful response example (`200 OK`)
```json
{
    "status": "200",
    "message": "Image deleted successfully"
}
```

### 3. Reload Config

Reloads the changes made to `config.yaml` into the system without shutting down and restarting the API or the server (seamlessly/without downtime).

- **HTTP Method:** `POST`
    
- **Endpoint:** `/api/v2/reload_config`

- **Required Permission:** `reload-config`
    
- **Headers:**
    
    - `x-api-key`: `<api_key>`
        
- **Request Body:** None.
    

#### Successful response example(`200 OK`)
```json
{
    "status": "200",
    "message": "Configuration reloaded successfully"
}
```
### 4. Get Images

List uploaded images (`$DATA_DIR/${UPLOAD_FOLDER}`)

- **HTTP Method:** `GET`
    
- **Endpoint:** `/api/v2/get-images`

- **Required Permission:** `list`
    
- **Headers:**
    
    - `x-api-key`: `<api_key>`
        
- **Request Body:** None.
    

#### Successful response example(`200 OK`)
```json
{
    "status": "200",
    "images-list": [
        "cb03f2d0-0da8-4de6-ae74-d1c729da38b1.gif",
        "d1a9942d-2706-48fd-b448-b5c60bf7531c.gif"
    ]
}
```

### 5. Create API Key

Creates an API key

- **HTTP Method:** `POST`
    
- **Endpoint:** `/api/v2/create-api-key`

- **Required Permission:** `create-key`
    
- **Headers:**
    
    - `x-api-key`: `<api_key>`
        
- **Request Body:** 

    - 'new_key' query - Typing new API key
    - 'new_key_permissions' query - Typing new key permissions

- **Permissions:**

    - 'list' It's /api/v2/get-images permission
    - 'upload' It's /api/v2/upload permission
    - 'delete' It's /api/v2/delete permission
    - 'create-key' It's /api/v2/create-api-key permission
    - 'delete-key' It's /api/v2/delete-api-key permission
    - 'reload-config' It's /api/v2/reload_config permission
    - 'update-permissions' It's /api/v2/update-permissions permission

#### Successful response example(`200 OK`)
```json
{
    "status": "200",
    "message": "New API Key created successfully",
    "api_key": "6.notsecretkeylol"
}
```

### 6. Delete API Key

Creates an API key

- **HTTP Method:** `DELETE`
    
- **Endpoint:** `/api/v2/delete-api-key`

- **Required Permission:** `delete-key`
    
- **Headers:**
    
    - `x-api-key`: `<api_key>`
        
- **Request Body:** 

    - 'entry_key' query - Typing want to delete API key


#### Successful response example(`200 OK`)
```json
{
    "status": "200",
    "message": "API Key deleted successfully"
}
```

#### Successful response example(`200 OK`)
```json
{
    "status": "200",
    "message": "New API Key created successfully",
    "api_key": "6.notsecretkeylol"
}
```

### 7. Change API Key Permission

Creates an API key

- **HTTP Method:** `POST`
    
- **Endpoint:** `/api/v2/update-permissions`

- **Required Permission:** `update-permissions`
    
- **Headers:**
    
    - `x-api-key`: `<api_key>`
        
- **Request Body:** 

    - 'entry_key' query - Typing want to delete API key
    - 'new_permissions' query - The new permissions


#### Successful response example(`200 OK`)
```json
{
    "status": "200",
    "message": "Permission changed successfully"
}
```


## 8. Storage Details

- All uploaded files are stored unencrypted (**raw**) under `$DATA_DIR/<UPLOAD_FOLDER>`. `DATA_DIR` defaults to `/app/data/`; `UPLOAD_FOLDER` defaults to `images`. `DATA_DIR` is read once at startup; `UPLOAD_FOLDER` is read from `config.yaml`. `main.py` creates `$DATA_DIR/<UPLOAD_FOLDER>` if missing. Static hosting is `URL_PREFIX`, separate from `DATA_DIR`.
    
- To prevent conflicts, file names on the disk are saved to be exactly identical to the unique `image_id` value generated by the API.

- API keys are stored in the SQLite database `$DATA_DIR/api_keys.db` (`api_keys.db`); no migrations; table `api_keys(uid INTEGER PRIMARY KEY AUTOINCREMENT, api_key TEXT NOT NULL, permissions TEXT NOT NULL)`; `PRAGMA journal_mode=WAL`; `timeout=5`.

###  9. How to self-host?
The project is available on [Docker Hub](https://hub.docker.com/r/cakiejoy/imagebin-api). You can pull the image by typing:

```bash
docker pull cakiejoy/imagebin-api:latest
```

and run the Docker Compose file located in the [GitHub/CakieJoy/compose-stack](https://github.com/CakieJoy/compose-stack) repository.
