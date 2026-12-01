import os
import shutil

DATA_DIR = os.environ.get("DATA_DIR", "/app/data/")

# * check config
if os.path.exists(DATA_DIR + "config.yaml"):
    pass
else:
    shutil.copyfile("/app/templates/config.template.yaml", DATA_DIR + "config.yaml")

if os.path.exists(DATA_DIR + "templates/404.html"):
    pass
else:
    os.makedirs(DATA_DIR + "templates/", exist_ok=True)
    shutil.copyfile("/app/templates/404.template.html", DATA_DIR + "templates/404.html")