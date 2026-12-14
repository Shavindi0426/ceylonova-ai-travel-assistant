
import json
import csv
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer


# ==========================================
# 1. PROJECT CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

DATASET_FILE = BASE_DIR / "evaluation" / "expanded_evaluation_dataset.json"

CHROMA_DB_PATH = BASE_DIR / "vector_db"

OUTPUT_FILE = BASE_DIR / "evaluation" / "expanded_retrieval_evaluation_results.csv"

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

COLLECTIONS = {
    "Version 1 - Character Based": "sri_lanka_tourism",
    "Version 2 - Recursive": "sri_lanka_tourism_v2"
}

K_VALUES = [3, 5, 10]

# Retrieve enough chunks to obtain up to 10 distinct documents.
RETRIEVAL_CANDIDATES = 100


# ==========================================
# 2. LOAD EVALUATION DATASET
# ==========================================

def load_evaluation_dataset():

    with open(DATASET_FILE, "r", encoding="utf-8") as file:
        dataset = json.load(file)

    print(f"Loaded {len(dataset)} evaluation questions.")

    return dataset


# ==========================================
# 3. INITIALIZE MODEL AND CHROMADB
# ==========================================

print("\nLoading Sentence Transformer model...")

model = SentenceTransformer(MODEL_NAME)

print("Model loaded successfully.")

print("\nConnecting to ChromaDB...")

client = chromadb.PersistentClient(
    path=str(CHROMA_DB_PATH)
)

print("ChromaDB connected successfully.")


# ==========================================
# 4. RETRIEVE DOCUMENTS
# ==========================================

def retrieve_documents(question, collection_name):

    collection = client.get_collection(
        name=collection_name
    )

    query_embedding = model.encode(
        question,
        normalize_embeddings=True
    )

    result_count = min(
        RETRIEVAL_CANDIDATES,
        collection.count()
    )

    results = collection.query(
        query_embeddings=[
            query_embedding.tolist()
        ],
        n_results=result_count,
        include=[
            "metadatas",
            "distances"
        ]
    )

    metadatas = results["metadatas"][0]

    # Deduplicate documents while preserving retrieval rank.
    retrieved_documents = []

    seen_documents = set()

    for metadata in metadatas:

        document_id = metadata.get("document_id")

        # Fallback if document_id is unavailable.
        if not document_id:
            source_file = metadata.get("source_file", "")
            document_id = Path(source_file).stem

        if not document_id:
            continue

        if document_id not in seen_documents:

            seen_documents.add(document_id)

            retrieved_documents.append(document_id)

    return retrieved_documents


# ==========================================
# 5. CALCULATE PRECISION@K
# ==========================================

def precision_at_k(retrieved, relevant, k):

    top_k = retrieved[:k]

    relevant_count = sum(
        1 for document in top_k
        if document in relevant
    )

    return relevant_count / k


# ==========================================
# 6. CALCULATE RECALL@K
# ==========================================

def recall_at_k(retrieved, relevant, k):

    if not relevant:
        return 0.0

    top_k = retrieved[:k]

    relevant_count = sum(
        1 for document in top_k
        if document in relevant
    )

    return relevant_count / len(relevant)


# ==========================================
# 7. CALCULATE RECIPROCAL RANK
# ==========================================

def reciprocal_rank(retrieved, relevant):

    for rank, document in enumerate(retrieved, start=1):

        if document in relevant:
            return 1 / rank

    return 0.0


# ==========================================
# 8. EVALUATE ONE COLLECTION
# ==========================================

def evaluate_collection(dataset, collection_name, version_name):

    print("\n" + "=" * 65)
    print(f"EVALUATING: {version_name}")
    print("=" * 65)

    evaluation_results = []

    for item in dataset:

        question_id = item["question_id"]

        question = item["question"]

        relevant_documents = set(
            item["relevant_document_ids"]
        )

        retrieved_documents = retrieve_documents(
            question,
            collection_name
        )

        rr = reciprocal_rank(
            retrieved_documents,
            relevant_documents
        )

        result = {
             "version": version_name,
             "question_id": question_id,
             "question": question,
             "answerability": item.get("answerability", "unknown"),
             "category": item.get("category", "unknown"),
             "retrieved_documents": retrieved_documents,
             "relevant_documents": list(relevant_documents),
             "mrr": rr
        }

        for k in K_VALUES:

            result[f"precision@{k}"] = precision_at_k(
                retrieved_documents,
                relevant_documents,
                k
            )

            result[f"recall@{k}"] = recall_at_k(
                retrieved_documents,
                relevant_documents,
                k
            )

        evaluation_results.append(result)

        print(f"\nQuestion: {question_id}")

        print("Retrieved documents:")

        for rank, document in enumerate(
            retrieved_documents[:10], start=1
        ):
            print(f"{rank}. {document}")

        print(f"MRR: {rr:.4f}")

        for k in K_VALUES:

            print(
                f"Precision@{k}: "
                f"{result[f'precision@{k}']:.4f}"
            )

            print(
                f"Recall@{k}: "
                f"{result[f'recall@{k}']:.4f}"
            )

    return evaluation_results


# ==========================================
# 9. CALCULATE AVERAGE METRICS
# ==========================================


def calculate_average_metrics(results):

        # Use answerable and partially answerable questions
    # for retrieval metrics
    answerable_results = [
        result for result in results
        if result["answerability"] in ["present", "partial"]
    ]

    answerable_count = len(answerable_results)

    unanswerable_count = sum(
        1 for result in results
        if result["answerability"] == "absent"
    )

    metrics = [
        "precision@3",
        "recall@3",
        "precision@5",
        "recall@5",
        "precision@10",
        "recall@10",
        "mrr"
    ]

    summary = {}

    for metric in metrics:

        if answerable_count > 0:
            summary[metric] = sum(
                result[metric]
                for result in answerable_results
            ) / answerable_count
        else:
            summary[metric] = 0.0

    summary["answerable_count"] = answerable_count
    summary["unanswerable_count"] = unanswerable_count

    return summary


# ==========================================
# 10. SAVE RESULTS TO CSV
# ==========================================

def save_results(all_results):

    fieldnames = [
    "version",
    "question_id",
    "question",
    "answerability",
    "category",
    "retrieved_documents",
    "relevant_documents",
    "precision@3",
    "recall@3",
    "precision@5",
    "recall@5",
    "precision@10",
    "recall@10",
    "mrr"
]

    with open(
        OUTPUT_FILE,
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )

        writer.writeheader()

        for result in all_results:

            row = result.copy()

            row["retrieved_documents"] = "; ".join(
                row["retrieved_documents"]
            )

            row["relevant_documents"] = "; ".join(
                row["relevant_documents"]
            )

            writer.writerow(row)

    print(f"\nResults saved to: {OUTPUT_FILE}")


# ==========================================
# 11. MAIN EVALUATION
# ==========================================


def main():

    dataset = load_evaluation_dataset()

    all_results = []

    summaries = {}

    for version_name, collection_name in COLLECTIONS.items():

        results = evaluate_collection(
            dataset,
            collection_name,
            version_name
        )

        all_results.extend(results)

        summaries[version_name] = (
            calculate_average_metrics(results)
        )

    # Display evaluation dataset summary
    print("\n" + "=" * 75)
    print("EVALUATION DATASET SUMMARY")
    print("=" * 75)

    # Both versions use the same evaluation questions
    first_summary = next(iter(summaries.values()))

    print(
        f"Answerable questions: "
        f"{first_summary['answerable_count']}"
    )

    print(
        f"Unanswerable questions: "
        f"{first_summary['unanswerable_count']}"
    )

    print(
        "\nRetrieval metrics are calculated using "
        "answerable questions only."
    )

    # Display comparison
    print("\n" + "=" * 75)
    print("VERSION 1 VS VERSION 2 - RETRIEVAL COMPARISON")
    print("=" * 75)

    print(
        f"\n{'Metric':<20}"
        f"{'Version 1':<20}"
        f"{'Version 2':<20}"
    )

    print("-" * 60)

    for metric in [
        "precision@3",
        "recall@3",
        "precision@5",
        "recall@5",
        "precision@10",
        "recall@10",
        "mrr"
    ]:

        v1 = summaries[
            "Version 1 - Character Based"
        ][metric]

        v2 = summaries[
            "Version 2 - Recursive"
        ][metric]

        print(
            f"{metric:<20}"
            f"{v1:<20.4f}"
            f"{v2:<20.4f}"
        )

    # Save detailed evaluation results
    save_results(all_results)

    print("\nRetrieval evaluation completed!")


if __name__ == "__main__":
    main()
