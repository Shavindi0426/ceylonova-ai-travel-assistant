
import json
from pathlib import Path

from langchain_text_splitters import RecursiveCharacterTextSplitter


# Project directories
BASE_DIR = Path(__file__).resolve().parent.parent

TEXT_FOLDER = BASE_DIR / "documents" / "text"

# Only cleaned provincial knowledge documents
PROVINCIAL_KNOWLEDGE_FOLDER = (
    BASE_DIR / "documents" / "provincial_tourism" / "knowledge"
)

# Separate V4 output - do not overwrite V2
OUTPUT_FILE = BASE_DIR / "data" / "chunks_v4.json"


# Chunking configuration
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200


# Initialize recursive text splitter
text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    separators=["\n\n", "\n", ". ", " ", ""],
    length_function=len,
    keep_separator=True
)


def clean_text(text):
    """
    Clean unnecessary whitespace.
    """

    return "\n".join(
        line.strip()
        for line in text.splitlines()
        if line.strip()
    )


def process_documents():

    all_chunks = []

    # Collect original extracted tourism text documents
    text_files = sorted(TEXT_FOLDER.glob("*.txt"))

    # Collect only cleaned provincial knowledge documents
    provincial_files = sorted(
        PROVINCIAL_KNOWLEDGE_FOLDER.glob("*.txt")
    )

    # Combine both collections
    all_files = (
        [(file, "text") for file in text_files]
        + [(file, "knowledge") for file in provincial_files]
    )

    print("\nV4 DOCUMENT COLLECTION SUMMARY")
    print("=" * 55)

    print(f"Original tourism documents: {len(text_files)}")
    print(f"Cleaned provincial knowledge documents: {len(provincial_files)}")
    print(f"Total documents discovered: {len(all_files)}")

    print("=" * 55)

    # Check expected document count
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

            # Split using recursive text splitting
            document_chunks = text_splitter.split_text(cleaned_text)

            # Store chunks with metadata
            for chunk_index, chunk in enumerate(
                document_chunks, start=1
            ):

                chunk_data = {
                    "chunk_id": f"DOC{document_index}_CHUNK{chunk_index}",
                    "document_id": file_path.stem,
                    "source_file": file_path.name,
                    "source_folder": source_folder,
                    "chunk_number": chunk_index,
                    "chunking_version": "v4_recursive_clean",
                    "text": chunk
                }

                all_chunks.append(chunk_data)

            print(f"Generated chunks: {len(document_chunks)}")

        except Exception as error:

            print(f"Error processing {file_path.name}: {error}")

    # Save V4 chunks
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT_FILE.open("w", encoding="utf-8") as file:

        json.dump(
            all_chunks,
            file,
            indent=4,
            ensure_ascii=False
        )

    # Final summary
    print("\n" + "=" * 55)
    print("V4 CHUNKING SUMMARY")
    print("=" * 55)

    print(f"Original tourism documents: {len(text_files)}")
    print(f"Provincial knowledge documents: {len(provincial_files)}")
    print(f"Total documents discovered: {len(all_files)}")
    print(f"Total chunks generated: {len(all_chunks)}")

    print(f"Chunk size: {CHUNK_SIZE}")
    print(f"Chunk overlap: {CHUNK_OVERLAP}")

    print(f"Output file: {OUTPUT_FILE}")

    print("\nV4 document chunking completed!")


if __name__ == "__main__":
    process_documents()
