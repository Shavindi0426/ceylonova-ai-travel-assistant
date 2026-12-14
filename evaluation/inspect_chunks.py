
import json
from pathlib import Path

# Project paths
BASE_DIR = Path(__file__).resolve().parent.parent

CHUNKS_FILE = BASE_DIR / "data" / "chunks_v2.json"

DATASET_FILE = BASE_DIR / "evaluation" / "retrieval_dataset.json"


# Load evaluation questions
with open(DATASET_FILE, "r", encoding="utf-8") as file:
    evaluation_data = json.load(file)


# Load document chunks
with open(CHUNKS_FILE, "r", encoding="utf-8") as file:
    chunks_data = json.load(file)


# Create chunk lookup dictionary
chunk_lookup = {
    chunk["chunk_id"]: chunk
    for chunk in chunks_data
}


print("\nGROUND TRUTH VERIFICATION")
print("=" * 65)


for question_data in evaluation_data:

    print("\nQuestion ID:", question_data["question_id"])
    print("Question:", question_data["question"])

    print("-" * 65)

    for chunk_id in question_data["candidate_chunk_ids"]:

        chunk = chunk_lookup.get(chunk_id)

        if chunk is None:
            print(f"\nWARNING: {chunk_id} not found!")
            continue

        print("\nChunk ID:", chunk_id)
        print("Source:", chunk["source_file"])
        print("\nText:")
        print(chunk["text"])

        print("\n" + "-" * 65)
