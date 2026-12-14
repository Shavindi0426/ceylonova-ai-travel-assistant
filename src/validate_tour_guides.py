
import csv
from pathlib import Path
from collections import Counter
from datetime import datetime, date


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

INPUT_FILE = DATA_DIR / "tour_guides_all_districts.csv"
ISSUES_FILE = DATA_DIR / "tour_guides_validation_issues.csv"

TODAY = date.today()

REQUIRED_FIELDS = [
    "guide_id",
    "guide_name",
    "address"
]

CHECK_FIELDS = [
    "guide_name",
    "languages",
    "address",
    "contact_number",
    "email",
    "registration_number",
    "license_valid_till",
    "image_path"
]


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def is_missing(value):
    return value is None or str(value).strip() == ""


def parse_date(value):

    if is_missing(value):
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
# LOAD DATASET
# --------------------------------------------------

def load_dataset():

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Dataset not found: {INPUT_FILE}"
        )

    with open(
        INPUT_FILE,
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        reader = csv.DictReader(file)
        records = list(reader)

    return records


# --------------------------------------------------
# VALIDATE DATASET
# --------------------------------------------------

def validate_dataset(records):

    issues = []

    guide_ids = []
    registration_numbers = []

    district_counter = Counter()
    missing_counter = Counter()

    expired_count = 0
    valid_count = 0
    missing_license_count = 0
    invalid_license_count = 0

    multiple_search_districts = 0

    for index, guide in enumerate(records, start=2):

        guide_id = guide.get("guide_id", "").strip()

        # ------------------------------------------
        # REQUIRED FIELD CHECKS
        # ------------------------------------------

        for field in REQUIRED_FIELDS:

            if is_missing(guide.get(field)):

                issues.append({
                    "csv_row": index,
                    "guide_id": guide_id,
                    "field": field,
                    "issue": "Missing required field",
                    "value": guide.get(field, "")
                })

        # ------------------------------------------
        # MISSING DATA CHECKS
        # ------------------------------------------

        for field in CHECK_FIELDS:

            if is_missing(guide.get(field)):

                missing_counter[field] += 1

                issues.append({
                    "csv_row": index,
                    "guide_id": guide_id,
                    "field": field,
                    "issue": "Missing value",
                    "value": ""
                })

        # ------------------------------------------
        # GUIDE ID CHECK
        # ------------------------------------------

        if guide_id:
            guide_ids.append(guide_id)

        # ------------------------------------------
        # REGISTRATION NUMBER CHECK
        # ------------------------------------------

        registration = guide.get(
            "registration_number", ""
        ).strip()

        if registration:
            registration_numbers.append(registration)

        # ------------------------------------------
        # SEARCH DISTRICT CHECK
        # ------------------------------------------

        search_districts = [
            district.strip()
            for district in guide.get(
                "search_districts", ""
            ).split(",")
            if district.strip()
        ]

        for district in search_districts:
            district_counter[district] += 1

        if len(search_districts) > 1:

            multiple_search_districts += 1

            issues.append({
                "csv_row": index,
                "guide_id": guide_id,
                "field": "search_districts",
                "issue": "Guide appeared in multiple district searches",
                "value": ", ".join(search_districts)
            })

        # ------------------------------------------
        # LICENCE EXPIRY CHECK
        # ------------------------------------------

        license_value = guide.get(
            "license_valid_till", ""
        ).strip()

        if not license_value:

            missing_license_count += 1

        else:

            expiry_date = parse_date(license_value)

            if expiry_date is None:

                invalid_license_count += 1

                issues.append({
                    "csv_row": index,
                    "guide_id": guide_id,
                    "field": "license_valid_till",
                    "issue": "Unrecognized date format",
                    "value": license_value
                })

            elif expiry_date < TODAY:

                expired_count += 1

                issues.append({
                    "csv_row": index,
                    "guide_id": guide_id,
                    "field": "license_valid_till",
                    "issue": "Licence expiry date has passed",
                    "value": license_value
                })

            else:
                valid_count += 1

    # --------------------------------------------------
    # DUPLICATE CHECKS
    # --------------------------------------------------

    duplicate_ids = {
        key: count
        for key, count in Counter(guide_ids).items()
        if count > 1
    }

    duplicate_registrations = {
        key: count
        for key, count in Counter(
            registration_numbers
        ).items()
        if count > 1
    }

    for guide_id, count in duplicate_ids.items():

        issues.append({
            "csv_row": "",
            "guide_id": guide_id,
            "field": "guide_id",
            "issue": "Duplicate guide ID",
            "value": f"Appears {count} times"
        })

    for registration, count in duplicate_registrations.items():

        issues.append({
            "csv_row": "",
            "guide_id": "",
            "field": "registration_number",
            "issue": "Duplicate registration number",
            "value": f"{registration} appears {count} times"
        })

    return {
        "total_records": len(records),
        "unique_ids": len(set(guide_ids)),
        "duplicate_ids": duplicate_ids,
        "duplicate_registrations": duplicate_registrations,
        "missing": missing_counter,
        "districts": district_counter,
        "multiple_districts": multiple_search_districts,
        "expired": expired_count,
        "valid": valid_count,
        "missing_license": missing_license_count,
        "invalid_license": invalid_license_count,
        "issues": issues
    }


# --------------------------------------------------
# SAVE VALIDATION ISSUES
# --------------------------------------------------

def save_issues(issues):

    fields = [
        "csv_row",
        "guide_id",
        "field",
        "issue",
        "value"
    ]

    with open(
        ISSUES_FILE,
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fields
        )

        writer.writeheader()
        writer.writerows(issues)

    print(f"\nValidation issues saved to: {ISSUES_FILE}")


# --------------------------------------------------
# DISPLAY VALIDATION REPORT
# --------------------------------------------------

def display_report(result):

    print("\n" + "=" * 60)
    print("CEYLONOVA - TOUR GUIDE DATA VALIDATION REPORT")
    print("=" * 60)

    print(f"\nTotal records: {result['total_records']}")
    print(f"Unique guide IDs: {result['unique_ids']}")

    print("\n--- DUPLICATE CHECK ---")

    print(
        f"Duplicate guide IDs: "
        f"{len(result['duplicate_ids'])}"
    )

    print(
        f"Duplicate registration numbers: "
        f"{len(result['duplicate_registrations'])}"
    )

    print("\n--- MISSING DATA CHECK ---")

    for field in CHECK_FIELDS:

        print(
            f"{field}: "
            f"{result['missing'].get(field, 0)}"
        )

    print("\n--- DISTRICT CHECK ---")

    print(
        f"Guides appearing in multiple district searches: "
        f"{result['multiple_districts']}"
    )

    print("\nDistrict record distribution:")

    for district, count in result["districts"].most_common():

        print(f"{district}: {count}")

    print("\n--- LICENCE CHECK ---")

    print(f"Valid expiry dates: {result['valid']}")
    print(f"Expired licences: {result['expired']}")
    print(f"Missing expiry dates: {result['missing_license']}")
    print(f"Unrecognized expiry dates: {result['invalid_license']}")

    print("\n--- VALIDATION SUMMARY ---")

    print(f"Total identified issues: {len(result['issues'])}")

    print("=" * 60)


# --------------------------------------------------
# MAIN
# --------------------------------------------------

if __name__ == "__main__":

    print("Loading tour guide dataset...")

    records = load_dataset()

    print(f"Loaded {len(records)} records.")

    result = validate_dataset(records)

    display_report(result)

    save_issues(result["issues"])

    print("\nValidation completed successfully.")
