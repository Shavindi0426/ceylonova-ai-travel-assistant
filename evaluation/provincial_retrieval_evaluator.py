
import sys
import os
import json
import csv
import importlib
from pathlib import Path

# ==========================================
# 1. PROJECT CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(BASE_DIR))

DATASET_PATH = (
    BASE_DIR / "evaluation" /
    "provincial_evaluation_dataset.json"
)

OUTPUT_DIR = BASE_DIR / "evaluation"

TOP_K = 10

COLLECTIONS = {
    "V4": "sri_lanka_tourism_v4",
    "V5": "sri_lanka_tourism_v5"
}

METRICS = [
    "precision@3",
    "recall@3",
    "precision@5",
    "recall@5",
    "precision@10",
    "recall@10",
    "mrr"
]


# ==========================================
# 2. LOAD DATASET
# ==========================================

with open(DATASET_PATH, "r", encoding="utf-8") as file:
    evaluation_data = json.load(file)

print("Loaded provincial questions:", len(evaluation_data))


# ==========================================
# 3. RETRIEVAL METRICS
# ==========================================

def precision_at_k(retrieved, relevant, k):

    count = sum(
        1 for doc in retrieved[:k]
        if doc in relevant
    )

    return count / k


def recall_at_k(retrieved, relevant, k):

    if not relevant:
        return 0.0

    count = sum(
        1 for doc in retrieved[:k]
        if doc in relevant
    )

    return count / len(relevant)


def reciprocal_rank(retrieved, relevant):

    for rank, doc in enumerate(retrieved, start=1):

        if doc in relevant:
            return 1 / rank

    return 0.0


# ==========================================
# 4. LOAD RETRIEVER
# ==========================================

def load_retriever(collection_name):

    os.environ["CEYLONOVA_COLLECTION"] = collection_name

    if "src.retriever" in sys.modules:

        module = importlib.reload(
            sys.modules["src.retriever"]
        )

    else:

        module = importlib.import_module(
            "src.retriever"
        )

    print("Active collection:", module.COLLECTION_NAME)
    print("Available chunks:", module.collection.count())

    return module


# ==========================================
# 5. EVALUATE COLLECTION
# ==========================================

def evaluate_collection(version, collection_name):

    print("\n" + "=" * 65)
    print(f"PROVINCIAL EVALUATION: {version}")
    print("=" * 65)

    retriever = load_retriever(collection_name)

    all_results = []

    for item in evaluation_data:

        question_id = item["question_id"]
        question = item["question"]

        print("\nEvaluating:", question_id)
        print("Question:", question)

        results = retriever.retrieve_documents(
            question,
            top_k=TOP_K
        )

        retrieved_documents = []

        for result in results:

            document_id = result["metadata"].get(
                "document_id"
            )

            if (
                document_id
                and document_id not in retrieved_documents
            ):
                retrieved_documents.append(document_id)

        retrieved_documents = retrieved_documents[:TOP_K]

        relevant_documents = item.get(
            "relevant_document_ids", []
        )

        metrics = {
            "precision@3": precision_at_k(
                retrieved_documents, relevant_documents, 3
            ),
            "recall@3": recall_at_k(
                retrieved_documents, relevant_documents, 3
            ),
            "precision@5": precision_at_k(
                retrieved_documents, relevant_documents, 5
            ),
            "recall@5": recall_at_k(
                retrieved_documents, relevant_documents, 5
            ),
            "precision@10": precision_at_k(
                retrieved_documents, relevant_documents, 10
            ),
            "recall@10": recall_at_k(
                retrieved_documents, relevant_documents, 10
            ),
            "mrr": reciprocal_rank(
                retrieved_documents, relevant_documents
            )
        }

        row = {
            "version": version,
            "question_id": question_id,
            "question": question,
            "answerability": item.get("answerability"),
            "retrieved_documents": "; ".join(
                retrieved_documents
            ),
            "relevant_documents": "; ".join(
                relevant_documents
            ),
            **metrics
        }

        all_results.append(row)

        print("Retrieved:", retrieved_documents)
        print("MRR:", round(metrics["mrr"], 4))

    return all_results


# ==========================================
# 6. CALCULATE SUMMARY
# ==========================================

def calculate_summary(results):

    answerable = [
        row for row in results
        if row["answerability"] in ["present", "partial"]
    ]

    summary = {}

    count = len(answerable)

    for metric in METRICS:

        summary[metric] = (
            sum(row[metric] for row in answerable) / count
            if count else 0.0
        )

    summary["answerable_count"] = count

    summary["unanswerable_count"] = sum(
        1 for row in results
        if row["answerability"] == "absent"
    )

    return summary


# ==========================================
# 7. SAVE CSV
# ==========================================

def save_csv(results, filename):

    if not results:
        return

    output_path = OUTPUT_DIR / filename

    with open(
        output_path,
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=results[0].keys()
        )

        writer.writeheader()
        writer.writerows(results)

    print("Saved:", output_path)


# ==========================================
# 8. CREATE COMPARISON
# ==========================================

def create_comparison(v4_results, v5_results):

    v4_lookup = {
        row["question_id"]: row
        for row in v4_results
    }

    v5_lookup = {
        row["question_id"]: row
        for row in v5_results
    }

    comparison = []

    for item in evaluation_data:

        question_id = item["question_id"]

        v4 = v4_lookup[question_id]
        v5 = v5_lookup[question_id]

        row = {
            "question_id": question_id,
            "question": item["question"],
            "answerability": item.get("answerability"),
            "v4_retrieved_documents": v4["retrieved_documents"],
            "v5_retrieved_documents": v5["retrieved_documents"]
        }

        for metric in METRICS:

            row[f"v4_{metric}"] = v4[metric]
            row[f"v5_{metric}"] = v5[metric]

            row[f"difference_{metric}"] = (
                v5[metric] - v4[metric]
            )

        comparison.append(row)

    return comparison


# ==========================================
# 9. MAIN PROGRAM
# ==========================================

def main():

    print("\nCEYLONOVA PROVINCIAL RETRIEVAL EVALUATION")

    v4_results = evaluate_collection(
        "V4",
        COLLECTIONS["V4"]
    )

    save_csv(
        v4_results,
        "provincial_v4_results.csv"
    )

    v5_results = evaluate_collection(
        "V5",
        COLLECTIONS["V5"]
    )

    save_csv(
        v5_results,
        "provincial_v5_results.csv"
    )

    v4_summary = calculate_summary(v4_results)
    v5_summary = calculate_summary(v5_results)

    comparison = create_comparison(
        v4_results,
        v5_results
    )

    save_csv(
        comparison,
        "provincial_v4_v5_comparison.csv"
    )

    print("\n" + "=" * 65)
    print("PROVINCIAL RETRIEVAL PERFORMANCE")
    print("=" * 65)

    print(
        f"{'Metric':<20}{'V4':>12}"
        f"{'V5':>12}{'Difference':>15}"
    )

    print("-" * 60)

    for metric in METRICS:

        v4 = v4_summary[metric]
        v5 = v5_summary[metric]

        print(
            f"{metric:<20}"
            f"{v4:>12.4f}"
            f"{v5:>12.4f}"
            f"{v5 - v4:>15.4f}"
        )

    print("\nAnswerable questions:",
          v4_summary["answerable_count"])

    print("Unanswerable questions:",
          v4_summary["unanswerable_count"])

    print("\nProvincial evaluation completed!")


if __name__ == "__main__":
    main()
