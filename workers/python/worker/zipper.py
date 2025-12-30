import zipfile
import os

def make_zip(zip_path, files):
    with zipfile.ZipFile(zip_path, "w") as z:
        for f in files:
            z.write(f, arcname=os.path.basename(f))
