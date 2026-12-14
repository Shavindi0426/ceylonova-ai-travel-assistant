
import json
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer


# ============================================================
# PROJECT DIRECTORIES
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent

CHUNKS_FILE = BASE_DIR / "data" / "chunks_v5.json"
CHROMA_DB_PATH = BASE_DIR / "vector_db"


# ============================================================
# EMBEDDING MODEL
# ============================================================

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


# ============================================================
# V5 CHROMADB COLLECTION
# ============================================================

COLLECTION_NAME = "sri_lanka_tourism_v5"


# ============================================================
# PROCESSING CONFIGURATION
# ============================================================

BATCH_SIZE = 32


# ============================================================
# LOAD CHUNKS
# ============================================================

def load_chunks():
    """Load text chunks from the V5 JSON file."""

    with CHUNKS_FILE.open("r", encoding="utf-8") as file:
        chunks = json.load(file)

    print(f"Loaded {len(chunks)} text chunks.")

    return chunks


# ============================================================
# GENERATE EMBEDDINGS
# ============================================================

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


# ============================================================
# STORE EMBEDDINGS IN CHROMADB
# ============================================================

def store_embeddings(chunks, embeddings):
    """Store embeddings and metadata in the V5 ChromaDB collection."""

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


# ============================================================
# MAIN EXECUTION
# ============================================================

def main():

    print("=" * 55)
    print("CEYLONOVA V5 EMBEDDING GENERATION")
    print("=" * 55)

    # Step 1: Check JSON file
    if not CHUNKS_FILE.exists():

        print(f"Chunks file not found: {CHUNKS_FILE}")
        return

    # Step 2: Load chunks
    chunks = load_chunks()

    if not chunks:
        print("No chunks found. Please check chunks_v5.json.")
        return

    # Step 3: Generate embeddings
    embeddings = generate_embeddings(chunks)

    # Step 4: Store embeddings
    collection = store_embeddings(chunks, embeddings)

    # Step 5: Final summary
    print("\n" + "=" * 55)
    print("V5 EMBEDDING SUMMARY")
    print("=" * 55)

    print(f"Total chunks processed: {len(chunks)}")
    print(f"Stored vectors: {collection.count()}")
    print(f"Collection name: {COLLECTION_NAME}")
    print(f"Vector database: {CHROMA_DB_PATH}")

    print("\nV5 embedding generation completed successfully!")


if __name__ == "__main__":
    main()
