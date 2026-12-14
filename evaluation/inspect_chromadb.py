
import chromadb
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

client = chromadb.PersistentClient(
    path=str(BASE_DIR / "vector_db")
)

collection = client.get_collection(
    name="sri_lanka_tourism_v2"
)

results = collection.get(
    where={
        "document_id": "02_annual_statistical_report_2023"
    },
    include=["metadatas", "documents"]
)

for chunk_id, metadata, document in zip(
    results["ids"],
    results["metadatas"],
    results["documents"]
):

    chunk_number = metadata.get("chunk_number")

    if chunk_number in [23, 24, 65, 66, 67, 68, 69]:

        print("\nChunk ID:", chunk_id)
        print("Metadata:", metadata)
        print("Text:", document[:500])
        print("-" * 60)
