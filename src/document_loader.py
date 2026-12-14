
from pathlib import Path
from pypdf import PdfReader


# Define project directories
BASE_DIR = Path(__file__).resolve().parent.parent

PDF_FOLDER = BASE_DIR / "documents" / "pdf"
TEXT_FOLDER = BASE_DIR / "documents" / "text"


def extract_text_from_pdf(pdf_path):
    """
    Extract text from a single PDF document.
    """

    reader = PdfReader(str(pdf_path))

    extracted_pages = []

    for page_number, page in enumerate(reader.pages, start=1):

        text = page.extract_text()

        if text:
            extracted_pages.append(
                f"\n--- Page {page_number} ---\n{text}"
            )

    return "\n".join(extracted_pages), len(reader.pages)


def process_documents():

    # Create output folder if it doesn't exist
    TEXT_FOLDER.mkdir(parents=True, exist_ok=True)

    pdf_files = list(PDF_FOLDER.glob("*.pdf"))

    print(f"\nFound {len(pdf_files)} PDF documents.\n")

    successful = 0
    failed = 0

    for pdf_path in pdf_files:

        try:
            print(f"Processing: {pdf_path.name}")

            extracted_text, page_count = extract_text_from_pdf(pdf_path)

            # Save extracted text
            output_file = TEXT_FOLDER / f"{pdf_path.stem}.txt"

            output_file.write_text(
                extracted_text,
                encoding="utf-8"
            )

            character_count = len(extracted_text)

            print(f"Pages: {page_count}")
            print(f"Extracted characters: {character_count}")
            print(f"Saved to: {output_file.name}\n")

            successful += 1

        except Exception as error:

            print(f"Error processing {pdf_path.name}: {error}\n")
            failed += 1

    print("=" * 50)
    print("DOCUMENT EXTRACTION SUMMARY")
    print("=" * 50)

    print(f"Total PDF documents: {len(pdf_files)}")
    print(f"Successfully processed: {successful}")
    print(f"Failed documents: {failed}")

    print("\nText extraction completed!")


if __name__ == "__main__":
    process_documents()
