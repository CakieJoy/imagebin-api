import hashlib
import sqlite3

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

import app_config as config

API_KEY_NAME = "X-API-KEY"
api_key_header = APIKeyHeader(name=API_KEY_NAME, auto_error=True)

def Update_API_Permissions(entry_key: str, new_permissions: str, req_permission: str = "update-permissions", security: str = Security(api_key_header)):
    try:
        uid_part, key_part = entry_key.split('.', 1)
    except ValueError as err:
        raise HTTPException(status_code=401, detail="API Key is wrongly formatted. It should be in the format '<uid>.<key>'") from err

    conn = sqlite3.connect(config.APIKEYDB_FILE, timeout=5)
    cursor = conn.cursor()
    hash_key_part = hashlib.sha256(key_part.encode("utf-8")).hexdigest()
    cursor.execute("UPDATE api_keys SET permissions = ? WHERE uid = ? AND api_key = ?", (new_permissions, uid_part, hash_key_part))
    conn.commit()
    if cursor.rowcount == 0:
        # * if key not exist in the db
        conn.close()
        raise HTTPException(status_code=404, detail="Entry key not found.")
    else:
        return {
            "status": "200",
            "message": "Permission changed successfully"
        }
    

