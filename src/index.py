import os
import shutil
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SOURCE_DB = BASE_DIR / "vector_db"
RUNTIME_DB = Path("/tmp/ceylonova_vector_db")

if not RUNTIME_DB.exists():
    shutil.copytree(SOURCE_DB, RUNTIME_DB)

os.environ["CHROMA_DB_PATH"] = str(RUNTIME_DB)

from src.api import app