
import csv
from pathlib import Path
from datetime import datetime, date


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

INPUT_FILE = DATA_DIR / "tour_guides_all_districts.csv"
OUTPUT_FILE = DATA_DIR / "tour_guides_cleaned.csv"

TODAY = date.today()


# --------------------------------------------------
# DATE HANDLING
# --------------------------------------------------

def parse_date(value):

    if not value:
        return None

    value = str(value).strip()

    formats = [
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%Y-%m-%dT%H:%M:%S",
        "%d-%m-%Y",
        "%m/%d/%Y"
    ]

    for fmt in formats:

        try:
            return datetime.strptime(value, fmt).date()

        except ValueError:
            continue

    return None


# --------------------------------------------------
# CLEAN TEXT VALUES
# --------------------------------------------------

def clean_text(value):

    if value is None:
        return ""

    return str(value).strip()


def clean_languages(value):

    if not value or not str(value).strip():
        return "Not specified"

    if isinstance(value, str):
        return ", ".join(
            item.strip()
            for item in value.split(",")
            if item.strip()
        )

    return str(value).strip()


def clean_districts(value):

    if not value:
        return ""

    districts = [
        district.strip()
        for district in str(value).split(",")
        if district.strip()
    ]

    # Remove repeated district names while preserving order.
    districts = list(dict.fromkeys(districts))

    return ", ".join(districts)


# --------------------------------------------------
# DETERMINE LICENCE STATUS
# --------------------------------------------------

def get_license_status(expiry_value):

    expiry_date = parse_date(expiry_value)

    if not expiry_value:
        return "Unknown"

    if expiry_date is None:
        return "Unknown"

    if expiry_date < TODAY:
        return "Expired"

    return "Valid"


# --------------------------------------------------
# CLEAN ONE GUIDE RECORD
# --------------------------------------------------

def clean_guide(guide):

    cleaned = {}

    cleaned["guide_id"] = clean_text(
        guide.get("guide_id")
    )

    cleaned["guide_name"] = clean_text(
        guide.get("guide_name")
    )

    cleaned["title"] = clean_text(
        guide.get("title")
    )

    cleaned["search_districts"] = clean_districts(
        guide.get("search_districts")
    )

    cleaned["search_provinces"] = clean_districts(
        guide.get("search_provinces")
    )

    cleaned["verified_service_district"] = clean_text(
        guide.get("verified_service_district")
    )

    cleaned["guide_type"] = clean_text(
        guide.get("guide_type")
    )

    cleaned["languages"] = clean_languages(
        guide.get("languages")
    )

    cleaned["address"] = clean_text(
        guide.get("address")
    )

    cleaned["contact_number"] = clean_text(
        guide.get("contact_number")
    )

    cleaned["contact_number_2"] = clean_text(
        guide.get("contact_number_2")
    )

    cleaned["email"] = clean_text(
        guide.get("email")
    )

    cleaned["registration_number"] = clean_text(
        guide.get("registration_number")
    )

    cleaned["registered_date"] = clean_text(
        guide.get("registered_date")
    )

    cleaned["license_valid_till"] = clean_text(
        guide.get("license_valid_till")
    )

    cleaned["license_status"] = get_license_status(
        cleaned["license_valid_till"]
    )

    cleaned["image_path"] = clean_text(
        guide.get("image_path")
    )

    cleaned["source"] = clean_text(
        guide.get("source")
    )

    return cleaned


# --------------------------------------------------
# LOAD ORIGINAL DATASET
# --------------------------------------------------

def load_guides():

    if not INPUT_FILE.exists():

        raise FileNotFoundError(
            f"Input dataset not found: {INPUT_FILE}"
        )

    with open(
        INPUT_FILE,
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        reader = csv.DictReader(file)

        return list(reader)


# --------------------------------------------------
# SAVE CLEANED DATASET
# --------------------------------------------------

def save_guides(guides):

    DATA_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    if not guides:
        raise ValueError("No guide records available to save.")

    columns = list(guides[0].keys())

    with open(
        OUTPUT_FILE,
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=columns
        )

        writer.writeheader()
        writer.writerows(guides)


# --------------------------------------------------
# DISPLAY CLEANING SUMMARY
# --------------------------------------------------

def display_summary(original_count, cleaned_guides):

    valid = sum(
        1 for guide in cleaned_guides
        if guide["license_status"] == "Valid"
    )

    expired = sum(
        1 for guide in cleaned_guides
        if guide["license_status"] == "Expired"
    )

    unknown = sum(
        1 for guide in cleaned_guides
        if guide["license_status"] == "Unknown"
    )

    missing_languages = sum(
        1 for guide in cleaned_guides
        if guide["languages"] == "Not specified"
    )

    missing_images = sum(
        1 for guide in cleaned_guides
        if not guide["image_path"]
    )

    print("\n" + "=" * 55)
    print("CEYLONOVA - DATA CLEANING REPORT")
    print("=" * 55)

    print(f"Original records: {original_count}")
    print(f"Cleaned records: {len(cleaned_guides)}")

    print("\n--- LICENCE STATUS ---")
    print(f"Valid: {valid}")
    print(f"Expired: {expired}")
    print(f"Unknown: {unknown}")

    print("\n--- MISSING INFORMATION ---")
    print(f"Languages not specified: {missing_languages}")
    print(f"Missing image paths: {missing_images}")

    print("\n--- OUTPUT ---")
    print(f"Cleaned dataset: {OUTPUT_FILE}")

    print("=" * 55)


# --------------------------------------------------
# MAIN
# --------------------------------------------------

if __name__ == "__main__":

    print("\nLoading original tour guide dataset...")

    original_guides = load_guides()

    print(f"Loaded {len(original_guides)} records.")

    cleaned_guides = []

    for guide in original_guides:

        cleaned_guides.append(
            clean_guide(guide)
        )

    save_guides(cleaned_guides)

    display_summary(
        len(original_guides),
        cleaned_guides
    )

    print("\nData cleaning completed successfully.")
