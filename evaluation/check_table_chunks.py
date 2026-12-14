
import chromadb
from pathlib import Path

# Project directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Connect to ChromaDB
client = chromadb.PersistentClient(
    path=str(BASE_DIR / "vector_db")
)

# Select Version 2 collection
collection = client.get_collection(
    name="sri_lanka_tourism_v2"
)

# Retrieve chunks from the annual statistical report
results = collection.get(
    where={
        "document_id": "02_annual_statistical_report_2023"
    },
    include=["metadatas", "documents"]
)

print("\nTABLE CHUNK VERIFICATION")
print("=" * 70)

target_chunks = [23, 24, 65, 66, 67, 68, 69]

found_chunks = []

for chunk_id, metadata, document in zip(
    results["ids"],
    results["metadatas"],
    results["documents"]
):

    chunk_number = metadata.get("chunk_number")

    if chunk_number in target_chunks:

        found_chunks.append(chunk_number)

        print("\nChunk ID:", chunk_id)
        print("Document ID:", metadata.get("document_id"))
        print("Chunk Number:", chunk_number)
        print("\nText:")
        print(document[:1000])
        print("\n" + "-" * 70)

print("\nVERIFICATION SUMMARY")
print("=" * 70)

for number in target_chunks:

    if number in found_chunks:
        print(f"Chunk {number}: FOUND")
    else:
        print(f"Chunk {number}: NOT FOUND")

print("\nVerification completed!")
