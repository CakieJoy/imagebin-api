import os

from fastapi import Depends, HTTPException

import app_config as config
from auth.v2_check_key import Check_API_key_AuthV2
from authv1 import API_key_check


def delete_image(image_id: str, security: str = Depends(API_key_check)):
    image_path = os.path.join(config.DATA_DIR + config.UPLOAD_FOLDER, image_id)
    if os.path.exists(image_path):
        os.remove(image_path)
        return {"status": "200", "message": "Image deleted successfully", "warning": "The APIv1 is deprecated, please us the APIv2 endpoints. APIv1 will be removed in the future."}
    else:
        raise HTTPException(status_code=404, detail="Image not found")
    

def delete_image_authv2(image_id: str, security: str = Depends(Check_API_key_AuthV2(req_permission="delete"))):
    image_path = os.path.join(config.DATA_DIR + config.UPLOAD_FOLDER, image_id)
    if os.path.exists(image_path):
        os.remove(image_path)
        return {"status": "200", "message": "Image deleted successfully"}
    else:
        raise HTTPException(status_code=404, detail="Image not found")