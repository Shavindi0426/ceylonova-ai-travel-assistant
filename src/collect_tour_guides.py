
import csv
import time
import requests

from pathlib import Path


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

API_URL = "https://www.srilanka.travel/api/guides"

LIMIT = 8
SORT = "name-asc"
REQUEST_DELAY = 1

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

OUTPUT_FILE = DATA_DIR / "tour_guides_all_districts.csv"
SUMMARY_FILE = DATA_DIR / "tour_guides_summary.csv"

DISTRICTS = {
    "Colombo": "Western",
    "Gampaha": "Western",
    "Kalutara": "Western",
    "Kandy": "Central",
    "Matale": "Central",
    "Nuwara Eliya": "Central",
    "Galle": "Southern",
    "Matara": "Southern",
    "Hambantota": "Southern",
    "Jaffna": "Northern",
    "Kilinochchi": "Northern",
    "Mannar": "Northern",
    "Mullaitivu": "Northern",
    "Vavuniya": "Northern",
    "Trincomalee": "Eastern",
    "Batticaloa": "Eastern",
    "Ampara": "Eastern",
    "Kurunegala": "North Western",
    "Puttalam": "North Western",
    "Anuradhapura": "North Central",
    "Polonnaruwa": "North Central",
    "Badulla": "Uva",
    "Monaragala": "Uva",
    "Ratnapura": "Sabaragamuwa",
    "Kegalle": "Sabaragamuwa"
}

COLUMNS = [
    "guide_id",
    "guide_name",
    "title",
    "search_districts",
    "search_provinces",
    "verified_service_district",
    "guide_type",
    "languages",
    "address",
    "contact_number",
    "contact_number_2",
    "email",
    "registration_number",
    "registered_date",
    "license_valid_till",
    "image_path",
    "source"
]


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def normalize_languages(languages):

    if not languages:
        return ""

    if isinstance(languages, list):
        return ", ".join(
            str(language).strip()
            for language in languages
            if language
        )

    if isinstance(languages, str):
        return languages.strip()

    return str(languages)


def merge_missing_fields(existing, new):

    """
    Preserve existing non-empty information.
    Fill missing fields using another API occurrence.
    """

    for key, value in new.items():

        if key in ["_search_districts", "_search_provinces"]:
            continue

        if existing.get(key) in [None, "", []] and value not in [None, "", []]:
            existing[key] = value


# --------------------------------------------------
# FETCH GUIDES FOR ONE DISTRICT
# --------------------------------------------------

def fetch_district_guides(session, district):

    district_guides = []
    page = 1
    total_pages = 1

    while page <= total_pages:

        params = {
            "page": page,
            "limit": LIMIT,
            "sort": SORT,
            "location": district
        }

        print(f"  Fetching page {page}...")

        try:

            response = session.get(
                API_URL,
                params=params,
                timeout=30
            )

            response.raise_for_status()

            data = response.json()

            guides = data.get("guides", [])
            pagination = data.get("pagination", {})

            if not isinstance(guides, list):
                raise ValueError("Invalid guides response.")

            returned_page = pagination.get("page")

            if returned_page != page:
                raise ValueError(
                    f"Unexpected page returned: {returned_page}"
                )

            total_pages = int(
                pagination.get("totalPages", 1)
            )

            district_guides.extend(guides)

            print(
                f"  Retrieved {len(guides)} guides. "
                f"District total so far: {len(district_guides)}"
            )

            page += 1

            if page <= total_pages:
                time.sleep(REQUEST_DELAY)

        except (
            requests.RequestException,
            ValueError,
            TypeError
        ) as error:

            print(
                f"  ERROR retrieving {district}, "
                f"page {page}: {error}"
            )

            return district_guides, False, str(error)

    return district_guides, True, ""


# --------------------------------------------------
# COLLECT ALL DISTRICTS
# --------------------------------------------------

def collect_all_guides():

    session = requests.Session()

    session.headers.update({
        "User-Agent": "Ceylonova Tourism Research Project"
    })

    all_guides = {}
    district_counts = {}

    try:

        for district, province in DISTRICTS.items():

            print("\n" + "=" * 55)
            print(f"DISTRICT: {district} ({province} Province)")
            print("=" * 55)

            guides, success, error = fetch_district_guides(
                session,
                district
            )

            district_counts[district] = {
                "count": len(guides),
                "status": (
                    "Success" if success
                    else "Partial" if guides
                    else "Failed"
                ),
                "error": error
            }

            for guide in guides:

                guide_id = guide.get("id")

                if guide_id is None:
                    print("  Skipping record without guide ID.")
                    continue

                guide_id = str(guide_id)

                if guide_id not in all_guides:

                    new_guide = guide.copy()

                    new_guide["_search_districts"] = set()
                    new_guide["_search_provinces"] = set()

                    all_guides[guide_id] = new_guide

                else:

                    merge_missing_fields(
                        all_guides[guide_id],
                        guide
                    )

                all_guides[guide_id]["_search_districts"].add(
                    district
                )

                all_guides[guide_id]["_search_provinces"].add(
                    province
                )

            print(
                f"Completed {district}: "
                f"{len(guides)} records retrieved. "
                f"Status: "
                f"{district_counts[district]['status']}"
            )

    finally:
        session.close()

    return all_guides, district_counts


# --------------------------------------------------
# SAVE ALL GUIDES TO CSV
# --------------------------------------------------

def save_guides(guides):

    DATA_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        OUTPUT_FILE,
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=COLUMNS
        )

        writer.writeheader()

        for guide in guides.values():

            writer.writerow({

                "guide_id": guide.get("id"),

                "guide_name": guide.get("name"),

                "title": guide.get("title"),

                "search_districts": ", ".join(
                    sorted(guide.get("_search_districts", set()))
                ),

                "search_provinces": ", ".join(
                    sorted(guide.get("_search_provinces", set()))
                ),

                # Leave blank until independently verified.
                "verified_service_district": "",

                "guide_type": guide.get("category"),

                "languages": normalize_languages(
                    guide.get("languages")
                ),

                "address": guide.get("address"),

                "contact_number": guide.get(
                    "contact_number"
                ),

                "contact_number_2": guide.get(
                    "contact_number_2"
                ),

                "email": guide.get("email"),

                "registration_number": guide.get(
                    "registration_number"
                ),

                "registered_date": guide.get(
                    "registered_date"
                ),

                "license_valid_till": guide.get(
                    "license_valid_till"
                ),

                "image_path": guide.get("image_path"),

                "source": "Sri Lanka Tourism Guide Directory"
            })

    print(f"\nSaved {len(guides)} unique guides.")
    print(f"Output: {OUTPUT_FILE}")


# --------------------------------------------------
# SAVE DISTRICT SUMMARY
# --------------------------------------------------

def save_summary(district_counts):

    DATA_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        SUMMARY_FILE,
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        writer = csv.writer(file)

        writer.writerow([
            "district",
            "province",
            "guide_count",
            "collection_status",
            "error"
        ])

        for district, province in DISTRICTS.items():

            result = district_counts.get(
                district,
                {
                    "count": 0,
                    "status": "Not processed",
                    "error": ""
                }
            )

            writer.writerow([
                district,
                province,
                result["count"],
                result["status"],
                result["error"]
            ])

    print(f"Summary saved: {SUMMARY_FILE}")


# --------------------------------------------------
# MAIN
# --------------------------------------------------

if __name__ == "__main__":

    print("\nCEYLONOVA - TOUR GUIDE DATA COLLECTION")
    print("Collecting guides from all 25 districts.")

    guides, district_counts = collect_all_guides()

    save_guides(guides)
    save_summary(district_counts)

    print("\n" + "=" * 55)
    print("COLLECTION SUMMARY")
    print("=" * 55)

    for district, result in district_counts.items():

        print(
            f"{district}: {result['count']} guides "
            f"({result['status']})"
        )

    successful = sum(
        1 for result in district_counts.values()
        if result["status"] == "Success"
    )

    failed = sum(
        1 for result in district_counts.values()
        if result["status"] == "Failed"
    )

    partial = sum(
        1 for result in district_counts.values()
        if result["status"] == "Partial"
    )

    print("-" * 55)
    print(f"Total unique guides: {len(guides)}")
    print(f"Successful districts: {successful}")
    print(f"Partially collected districts: {partial}")
    print(f"Failed districts: {failed}")

    print("\nData collection process completed.")
