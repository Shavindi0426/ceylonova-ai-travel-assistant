
import os
import shutil
from pathlib import Path

# Project root
BASE_DIR = Path(__file__).resolve().parent.parent

# Original ChromaDB directory bundled with the deployment
SOURCE_DB = BASE_DIR / "vector_db"

# Writable Vercel temporary directory
RUNTIME_DB = Path("/tmp/ceylonova_vector_db")

# Copy ChromaDB before importing the application
if not RUNTIME_DB.exists():
    if not SOURCE_DB.exists():
        raise RuntimeError(f"ChromaDB not found: {SOURCE_DB}")

    shutil.copytree(SOURCE_DB, RUNTIME_DB)

# Configure the retriever
os.environ["CHROMA_DB_PATH"] = str(RUNTIME_DB)

# Import FastAPI after database configuration
from src.api import app
