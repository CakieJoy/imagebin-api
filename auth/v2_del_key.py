import sqlite3

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

import app_config as config

API_KEY_NAME = "X-API-KEY"
api_key_header = APIKeyHeader(name=API_KEY_NAME, auto_error=True)

def Delete_API_key_AuthV2(entry_key: str, req_permission: str = "delete-key", security: str = Security(api_key_header)):
    try:
        if "." in entry_key:
            uid_part, key_part = entry_key.split('.', 1)
            conn = sqlite3.connect(config.APIKEYDB_FILE, timeout=5)
            cursor = conn.cursor()
            cursor.execute("DELETE FROM api_keys WHERE uid = ?", (uid_part,))
            if cursor.rowcount == 0:
                conn.close()
                raise HTTPException(status_code=404, detail="API Key not found")
            else:
                conn.commit()
                conn.close()
                del entry_key
                del key_part
                del uid_part
                return {
                    "status": "200",
                    "message": "API Key deleted successfully"
                }
        else:
            raise HTTPException(status_code=401, detail="API Key is wrongly formatted. It should be in the format '<uid>.<key>'")
    except HTTPException as http_exc:
        raise http_exc
    except Exception as err:
        raise HTTPException(status_code=500, detail="Error occurred while deleting API key") from err