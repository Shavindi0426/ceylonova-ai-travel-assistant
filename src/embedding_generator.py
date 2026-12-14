
import json
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer


# Project directories
BASE_DIR = Path(__file__).resolve().parent.parent

CHUNKS_FILE = BASE_DIR / "data" / "chunks_v4.json"
CHROMA_DB_PATH = BASE_DIR / "vector_db"


# Embedding model
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

# New V4 ChromaDB collection
COLLECTION_NAME = "sri_lanka_tourism_v4"

# Processing configuration
BATCH_SIZE = 32


def load_chunks():
    """Load text chunks from the V4 JSON file."""

    with CHUNKS_FILE.open("r", encoding="utf-8") as file:
        chunks = json.load(file)

    print(f"Loaded {len(chunks)} text chunks.")

    return chunks


def generate_embeddings(chunks):
    """Generate vector embeddings for all text chunks."""

    print("\nLoading Sentence Transformer model...")

    model = SentenceTransformer(MODEL_NAME)

    texts = [chunk["text"] for chunk in chunks]

    print("Generating embeddings...")

    embeddings = model.encode(
        texts,
        batch_size=BATCH_SIZE,
        show_progress_bar=True,
        normalize_embeddings=True
    )

    print(f"Generated {len(embeddings)} embeddings.")
    print(f"Embedding dimensions: {embeddings.shape[1]}")

    return embeddings


def store_embeddings(chunks, embeddings):
    """Store embeddings and metadata in the V4 ChromaDB collection."""

    print("\nConnecting to ChromaDB...")

    client = chromadb.PersistentClient(
        path=str(CHROMA_DB_PATH)
    )

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"}
    )

    print(f"Using collection: {COLLECTION_NAME}")
    print("Storing embeddings in ChromaDB...")

    for start in range(0, len(chunks), BATCH_SIZE):

        end = start + BATCH_SIZE

        batch_chunks = chunks[start:end]
        batch_embeddings = embeddings[start:end]

        ids = [
            chunk["chunk_id"]
            for chunk in batch_chunks
        ]

        documents = [
            chunk["text"]
            for chunk in batch_chunks
        ]

        metadatas = [
            {
                "document_id": chunk["document_id"],
                "source_file": chunk["source_file"],
                "source_folder": chunk["source_folder"],
                "chunk_number": chunk["chunk_number"],
                "chunking_version": chunk["chunking_version"]
            }
            for chunk in batch_chunks
        ]

        collection.upsert(
            ids=ids,
            embeddings=batch_embeddings.tolist(),
            documents=documents,
            metadatas=metadatas
        )

        print(
            f"Stored chunks {start + 1} "
            f"to {min(end, len(chunks))}"
        )

    print("\nChromaDB storage completed!")

    return collection


def main():

    print("=" * 55)
    print("CEYLONOVA V4 EMBEDDING GENERATION")
    print("=" * 55)

    # Step 1: Load chunks
    if not CHUNKS_FILE.exists():
        print(f"Chunks file not found: {CHUNKS_FILE}")
        return

    chunks = load_chunks()

    if not chunks:
        print("No chunks found. Please check chunks_v4.json.")
        return

    # Step 2: Generate embeddings
    embeddings = generate_embeddings(chunks)

    # Step 3: Store embeddings
    collection = store_embeddings(chunks, embeddings)

    print("\n" + "=" * 55)
    print("V4 EMBEDDING SUMMARY")
    print("=" * 55)

    print(f"Total chunks processed: {len(chunks)}")
    print(f"Stored vectors: {collection.count()}")
    print(f"Collection name: {COLLECTION_NAME}")
    print(f"Vector database: {CHROMA_DB_PATH}")

    print("\nV4 embedding generation completed successfully!")


if __name__ == "__main__":
    main()
