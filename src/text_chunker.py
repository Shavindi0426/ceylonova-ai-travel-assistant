
import re
import json
from pathlib import Path


# Project directories
BASE_DIR = Path(__file__).resolve().parent.parent

TEXT_FOLDER = BASE_DIR / "documents" / "text"
OUTPUT_FILE = BASE_DIR / "data" / "chunks.json"


# Chunking configuration
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200


def clean_text(text):
    """
    Clean unnecessary whitespace and formatting.
    """

    # Replace multiple spaces with a single space
    text = re.sub(r'[ \t]+', ' ', text)

    # Replace multiple newlines with a single newline
    text = re.sub(r'\n{3,}', '\n\n', text)

    return text.strip()


def split_text_into_chunks(text, chunk_size=CHUNK_SIZE,
                           overlap=CHUNK_OVERLAP):
    """
    Split text into overlapping chunks.
    """

    if chunk_size <= 0:
        raise ValueError("Chunk size must be positive.")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError(
            "Overlap must be non-negative and smaller than chunk size."
        )

    chunks = []

    start = 0

    while start < len(text):

        end = start + chunk_size

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        start += chunk_size - overlap

    return chunks


def process_documents():

    all_chunks = []

    text_files = sorted(TEXT_FOLDER.glob("*.txt"))

    print(f"\nFound {len(text_files)} text documents.\n")

    for file_index, file_path in enumerate(text_files, start=1):

        print(f"Processing: {file_path.name}")

        try:

            # Read document
            text = file_path.read_text(encoding="utf-8")

            # Clean document text
            cleaned_text = clean_text(text)

            # Split into chunks
            chunks = split_text_into_chunks(cleaned_text)

            # Store chunks with metadata
            for chunk_index, chunk in enumerate(chunks, start=1):

                chunk_data = {
                    "chunk_id": f"DOC{file_index}_CHUNK{chunk_index}",
                    "document_id": file_path.stem,
                    "source_file": file_path.name,
                    "chunk_number": chunk_index,
                    "text": chunk
                }

                all_chunks.append(chunk_data)

            print(f"Generated chunks: {len(chunks)}\n")

        except Exception as error:

            print(f"Error processing {file_path.name}: {error}\n")

    # Save all chunks as JSON
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT_FILE.open("w", encoding="utf-8") as file:

        json.dump(
            all_chunks,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("=" * 50)
    print("CHUNKING SUMMARY")
    print("=" * 50)

    print(f"Total documents: {len(text_files)}")
    print(f"Total chunks generated: {len(all_chunks)}")
    print(f"Output file: {OUTPUT_FILE}")


if __name__ == "__main__":
    process_documents()
