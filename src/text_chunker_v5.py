
import json
from pathlib import Path

from langchain_text_splitters import RecursiveCharacterTextSplitter


# ============================================================
# PROJECT DIRECTORIES
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent

# Original extracted tourism documents
TEXT_FOLDER = BASE_DIR / "documents" / "text"

# Only cleaned provincial knowledge documents
PROVINCIAL_KNOWLEDGE_FOLDER = (
    BASE_DIR / "documents" / "provincial_tourism" / "knowledge"
)

# Separate V5 output - do not overwrite previous versions
OUTPUT_FILE = BASE_DIR / "data" / "chunks_v5.json"


# ============================================================
# V5 CHUNKING CONFIGURATION
# ============================================================

CHUNK_SIZE = 1500
CHUNK_OVERLAP = 250


# ============================================================
# INITIALIZE RECURSIVE TEXT SPLITTER
# ============================================================

text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    separators=["\n\n", "\n", ". ", " ", ""],
    length_function=len,
    keep_separator=True
)


# ============================================================
# TEXT CLEANING
# ============================================================

def clean_text(text):
    """
    Remove unnecessary whitespace while preserving
    paragraph and line separation.
    """

    return "\n".join(
        line.strip()
        for line in text.splitlines()
        if line.strip()
    )


# ============================================================
# PROCESS DOCUMENTS
# ============================================================

def process_documents():

    all_chunks = []

    # Collect original extracted tourism text documents
    text_files = sorted(TEXT_FOLDER.glob("*.txt"))

    # Collect only cleaned provincial knowledge documents
    provincial_files = sorted(
        PROVINCIAL_KNOWLEDGE_FOLDER.glob("*.txt")
    )

    # Combine both document collections
    all_files = (
        [(file, "text") for file in text_files]
        + [(file, "knowledge") for file in provincial_files]
    )

    print("\nV5 DOCUMENT COLLECTION SUMMARY")
    print("=" * 55)

    print(f"Original tourism documents: {len(text_files)}")
    print(
        f"Cleaned provincial knowledge documents: "
        f"{len(provincial_files)}"
    )
    print(f"Total documents discovered: {len(all_files)}")

    print("=" * 55)

    # Validate expected document count
    if len(text_files) != 12:
        print(
            f"WARNING: Expected 12 original tourism documents, "
            f"but found {len(text_files)}."
        )

    if len(provincial_files) != 9:
        print(
            f"WARNING: Expected 9 provincial knowledge documents, "
            f"but found {len(provincial_files)}."
        )

    # Check that both source folders exist
    if not TEXT_FOLDER.exists():
        raise FileNotFoundError(
            f"Original tourism folder not found: {TEXT_FOLDER}"
        )

    if not PROVINCIAL_KNOWLEDGE_FOLDER.exists():
        raise FileNotFoundError(
            f"Provincial knowledge folder not found: "
            f"{PROVINCIAL_KNOWLEDGE_FOLDER}"
        )

    # Process each document
    for document_index, (file_path, source_folder) in enumerate(
        all_files, start=1
    ):

        print(f"\nProcessing: {file_path.name}")
        print(f"Source folder: {source_folder}")

        try:

            # Read document text
            text = file_path.read_text(encoding="utf-8")

            # Clean text
            cleaned_text = clean_text(text)

            if not cleaned_text:
                print("Skipped: Document contains no readable text.")
                continue

            # Split document into chunks
            document_chunks = text_splitter.split_text(cleaned_text)

            # Store chunks with metadata
            for chunk_index, chunk in enumerate(
                document_chunks, start=1
            ):

                chunk_data = {
                    "chunk_id": (
                        f"DOC{document_index}_CHUNK{chunk_index}"
                    ),
                    "document_id": file_path.stem,
                    "source_file": file_path.name,
                    "source_folder": source_folder,
                    "chunk_number": chunk_index,
                    "chunking_version": "v5_recursive_1500",
                    "text": chunk
                }

                all_chunks.append(chunk_data)

            print(f"Generated chunks: {len(document_chunks)}")

        except Exception as error:

            print(f"Error processing {file_path.name}: {error}")

    # ========================================================
    # SAVE V5 JSON
    # ========================================================

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT_FILE.open("w", encoding="utf-8") as file:

        json.dump(
            all_chunks,
            file,
            indent=4,
            ensure_ascii=False
        )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print("\n" + "=" * 55)
    print("V5 CHUNKING SUMMARY")
    print("=" * 55)

    print(f"Original tourism documents: {len(text_files)}")
    print(f"Provincial knowledge documents: {len(provincial_files)}")
    print(f"Total documents discovered: {len(all_files)}")
    print(f"Successfully processed chunks: {len(all_chunks)}")

    print(f"Chunk size: {CHUNK_SIZE}")
    print(f"Chunk overlap: {CHUNK_OVERLAP}")

    print(f"Output file: {OUTPUT_FILE}")

    print("\nV5 document chunking completed!")


# ============================================================
# MAIN EXECUTION
# ============================================================

if __name__ == "__main__":
    process_documents()
