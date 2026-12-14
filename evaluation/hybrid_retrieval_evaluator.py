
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
    BASE_DIR / "evaluation" / "expanded_evaluation_dataset.json"
)

TOP_K = 10

COLLECTIONS = {
    "V4": "sri_lanka_tourism_v4",
    "V5": "sri_lanka_tourism_v5"
}

OUTPUT_DIR = BASE_DIR / "evaluation"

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
# 2. LOAD EVALUATION DATASET
# ==========================================

with open(DATASET_PATH, "r", encoding="utf-8") as file:
    evaluation_data = json.load(file)

print("Loaded evaluation questions:", len(evaluation_data))


# ==========================================
# 3. RETRIEVAL METRICS
# ==========================================

def precision_at_k(retrieved, relevant, k):

    relevant_retrieved = sum(
        1 for doc in retrieved[:k] if doc in relevant
    )

    return relevant_retrieved / k


def recall_at_k(retrieved, relevant, k):

    if not relevant:
        return 0.0

    relevant_retrieved = sum(
        1 for doc in retrieved[:k] if doc in relevant
    )

    return relevant_retrieved / len(relevant)


def reciprocal_rank(retrieved, relevant):

    for rank, doc in enumerate(retrieved, start=1):

        if doc in relevant:
            return 1 / rank

    return 0.0


# ==========================================
# 4. LOAD SELECTED RETRIEVER
# ==========================================

def load_retriever(collection_name):

    print("\nLoading collection:", collection_name)

    # Set collection before importing the retriever
    os.environ["CEYLONOVA_COLLECTION"] = collection_name

    # Import or reload the retriever.
    # This initializes ChromaDB and rebuilds BM25
    # using the selected collection.

    if "src.retriever" in sys.modules:

        retriever_module = importlib.reload(
            sys.modules["src.retriever"]
        )

    else:

        retriever_module = importlib.import_module(
            "src.retriever"
        )

    print("\nActive collection:", retriever_module.COLLECTION_NAME)
    print("Available chunks:", retriever_module.collection.count())

    return retriever_module


# ==========================================
# 5. EVALUATE ONE COLLECTION
# ==========================================

def evaluate_collection(version, collection_name):

    print("\n" + "=" * 70)
    print(f"STARTING {version} EVALUATION")
    print("=" * 70)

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

        # Convert retrieved chunks into unique documents
        retrieved_documents = []

        for result in results:

            document_id = result["metadata"].get("document_id")

            if (
                document_id
                and document_id not in retrieved_documents
            ):
                retrieved_documents.append(document_id)

        # Keep the first 10 unique documents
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

        result_row = {
            "version": version,
            "question_id": question_id,
            "question": question,
            "answerability": item.get("answerability"),
            "category": item.get("category"),
            "retrieved_documents": "; ".join(retrieved_documents),
            "relevant_documents": "; ".join(relevant_documents),
            **metrics
        }

        all_results.append(result_row)

        print("Retrieved documents:", retrieved_documents)
        print("MRR:", round(metrics["mrr"], 4))

    return all_results


# ==========================================
# 6. CALCULATE AVERAGE METRICS
# ==========================================

def calculate_average_metrics(results):

    answerable_results = [
        result for result in results
        if result["answerability"] in ["present", "partial"]
    ]

    summary = {}

    count = len(answerable_results)

    for metric in METRICS:

        summary[metric] = (
            sum(result[metric] for result in answerable_results) / count
            if count > 0 else 0.0
        )

    summary["answerable_count"] = count

    summary["unanswerable_count"] = sum(
        1 for result in results
        if result["answerability"] == "absent"
    )

    return summary


# ==========================================
# 7. SAVE CSV RESULTS
# ==========================================

def save_csv(results, filename):

    if not results:
        print("No results to save:", filename)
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

    print("\nSaved:", output_path)


# ==========================================
# 8. CREATE V4 VS V5 COMPARISON
# ==========================================

def create_comparison(v4_results, v5_results):

    v4_lookup = {
        result["question_id"]: result
        for result in v4_results
    }

    v5_lookup = {
        result["question_id"]: result
        for result in v5_results
    }

    comparison_rows = []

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

        comparison_rows.append(row)

    return comparison_rows


# ==========================================
# 9. MAIN PROGRAM
# ==========================================

def main():

    print("\n" + "=" * 70)
    print("CEYLONOVA V4 VS V5 RETRIEVAL EVALUATION")
    print("=" * 70)

    # Run V4
    v4_results = evaluate_collection(
        "V4",
        COLLECTIONS["V4"]
    )

    save_csv(
        v4_results,
        "v4_hybrid_retrieval_results.csv"
    )

    # Run V5
    v5_results = evaluate_collection(
        "V5",
        COLLECTIONS["V5"]
    )

    save_csv(
        v5_results,
        "v5_hybrid_retrieval_results.csv"
    )

    # Calculate average metrics
    v4_summary = calculate_average_metrics(v4_results)
    v5_summary = calculate_average_metrics(v5_results)

    # Create question-level comparison
    comparison = create_comparison(
        v4_results,
        v5_results
    )

    save_csv(
        comparison,
        "v4_v5_retrieval_comparison.csv"
    )

    # ======================================
    # DISPLAY FINAL SUMMARY
    # ======================================

    print("\n" + "=" * 70)
    print("V4 VS V5 RETRIEVAL PERFORMANCE")
    print("=" * 70)

    print(f"{'Metric':<20}{'V4':>12}{'V5':>12}{'Difference':>15}")

    print("-" * 60)

    for metric in METRICS:

        v4_value = v4_summary[metric]
        v5_value = v5_summary[metric]

        difference = v5_value - v4_value

        print(
            f"{metric:<20}"
            f"{v4_value:>12.4f}"
            f"{v5_value:>12.4f}"
            f"{difference:>15.4f}"
        )

    print("-" * 60)

    print(
        "\nAnswerable questions:",
        v4_summary["answerable_count"]
    )

    print(
        "Unanswerable questions:",
        v4_summary["unanswerable_count"]
    )

    print("\nV4 and V5 evaluation completed successfully!")


if __name__ == "__main__":
    main()
