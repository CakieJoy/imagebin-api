import os
import uuid
from typing import Annotated

from fastapi import Depends, File, HTTPException, UploadFile

import app_config as config
from authv1 import API_key_check


def upload_image(image: Annotated[UploadFile, File(...)], security: str = Depends(API_key_check)):
    image_extension = os.path.splitext(image.filename)[1]
    
    if image_extension in config.SUPPORTED_EXTENSIONS:

        image_id = f"{uuid.uuid4()}{image_extension}"

        image_path = os.path.join(config.DATA_DIR + config.UPLOAD_FOLDER, image_id)

        with open(image_path, "wb") as buffer:
            buffer.write(image.file.read())

        access_url = f"http://{config.DOMAIN}{config.IMAGE_URL_PREFIX}/{image_id}"
        return {
            "status": "200",
            "image_id": image_id,
            "url": access_url,
            "message": "The APIv1 is deprecated, please us the APIv2 endpoints. APIv1 will be removed in the future."
        }
    else:
        raise HTTPException(status_code=400, detail={"message": "Unsupported file type", "supported_extensions": config.SUPPORTED_EXTENSIONS})
    

def upload_image_authv2(security: str, image: Annotated[UploadFile, File(...)], req_permission: str = "upload"):
    image_extension = os.path.splitext(image.filename)[1]
    
    if image_extension in config.SUPPORTED_EXTENSIONS:

        image_id = f"{uuid.uuid4()}{image_extension}"

        image_path = os.path.join(config.DATA_DIR + config.UPLOAD_FOLDER, image_id)

        with open(image_path, "wb") as buffer:
            buffer.write(image.file.read())

        access_url = f"http://{config.DOMAIN}{config.IMAGE_URL_PREFIX}/{image_id}"
        return {
            "status": "200",
            "image_id": image_id,
            "url": access_url
        }
    else:
        raise HTTPException(status_code=400, detail={"message": "Unsupported file type", "supported_extensions": config.SUPPORTED_EXTENSIONS})