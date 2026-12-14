
from pathlib import Path
import re
import os

import chromadb
from sentence_transformers import SentenceTransformer
from rank_bm25 import BM25Okapi


# ==========================================
# 1. PROJECT CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

CHROMA_DB_PATH = Path(
    os.getenv("CHROMA_DB_PATH", str(BASE_DIR / "vector_db"))
)

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

COLLECTION_NAME = os.getenv(
    "CEYLONOVA_COLLECTION",
    "sri_lanka_tourism_v5"
)

TOP_K = 5

CANDIDATE_K = 250

RRF_CONSTANT = 60


# ==========================================
# 2. LOAD MODEL AND CHROMADB
# ==========================================

print("Loading embedding model...")

model = SentenceTransformer(MODEL_NAME)

print("Connecting to ChromaDB...")

client = chromadb.PersistentClient(
    path=str(CHROMA_DB_PATH)
)

collection = client.get_collection(
    name=COLLECTION_NAME
)

print("Connected successfully!")
print("Available chunks:", collection.count())
print("Active collection:", COLLECTION_NAME)
print("Retrieval method: Hybrid (Semantic + BM25 + RRF)")
print("Top K:", TOP_K)
print("Candidate K:", CANDIDATE_K)
print("RRF Constant:", RRF_CONSTANT)


# ==========================================
# 3. LOAD DOCUMENTS FOR BM25
# ==========================================

print("\nLoading documents for BM25...")

all_records = collection.get(
    include=["documents", "metadatas"]
)

corpus = all_records["documents"]
chunk_ids = all_records["ids"]
metadata_list = all_records["metadatas"]


def tokenize(text):

    return re.findall(
        r"\b[\w,.-]+\b",
        text.lower()
    )


tokenized_corpus = [
    tokenize(text)
    for text in corpus
]

bm25 = BM25Okapi(tokenized_corpus)

print("BM25 index created successfully!")


# ==========================================
# 4. TABLE DETECTION HELPERS
# ==========================================

# Detects actual table headings such as:
# Table III:
# Table 1:
# Table 1 (Contd.)

TABLE_HEADING_PATTERN = re.compile(
    r"^\s*Table\s+([IVXLCDM]+|\d+)"
    r"\s*(?:\(\s*contd\.?\s*\))?"
    r"\s*[:.]?",
    re.IGNORECASE | re.MULTILINE
)


def normalize_table_id(table_id):

    return table_id.upper()


def extract_requested_tables(question):

    matches = re.findall(
        r"\btable\s+([ivxlcdm]+|\d+)\b",
        question,
        re.IGNORECASE
    )

    return list(
        dict.fromkeys(
            normalize_table_id(item)
            for item in matches
        )
    )


def find_table_headings(text):

    headings = []

    for match in TABLE_HEADING_PATTERN.finditer(text):

        table_id = normalize_table_id(
            match.group(1)
        )

        heading_text = match.group(0).lower()

        is_continuation = (
            "contd" in heading_text
        )

        headings.append({
            "table_id": table_id,
            "is_continuation": is_continuation,
            "position": match.start()
        })

    return headings


def get_document_chunks(document_id):

    records = collection.get(
        where={
            "document_id": document_id
        },
        include=[
            "documents",
            "metadatas"
        ]
    )

    chunks = []

    for chunk_id, text, metadata in zip(
        records["ids"],
        records["documents"],
        records["metadatas"]
    ):

        chunks.append({
            "chunk_id": chunk_id,
            "text": text,
            "metadata": metadata
        })

    chunks.sort(
        key=lambda item: int(
            item["metadata"]["chunk_number"]
        )
    )

    return chunks


# ==========================================
# 5. SEMANTIC RETRIEVAL
# ==========================================

def semantic_search(question, top_k=CANDIDATE_K):

    question_embedding = model.encode(
        question,
        normalize_embeddings=True
    )

    result_count = min(
        top_k,
        collection.count()
    )

    if result_count == 0:
        return []

    results = collection.query(
        query_embeddings=[
            question_embedding.tolist()
        ],
        n_results=result_count,
        include=[
            "documents",
            "metadatas",
            "distances"
        ]
    )

    output = []

    for i in range(len(results["ids"][0])):

        output.append({
            "chunk_id": results["ids"][0][i],
            "text": results["documents"][0][i],
            "metadata": results["metadatas"][0][i],
            "similarity": (
                1 - results["distances"][0][i]
            )
        })

    return output


# ==========================================
# 6. BM25 KEYWORD RETRIEVAL
# ==========================================

def keyword_search(question, top_k=CANDIDATE_K):

    tokens = tokenize(question)

    scores = bm25.get_scores(tokens)

    ranked_indices = sorted(
        range(len(scores)),
        key=lambda i: scores[i],
        reverse=True
    )

    output = []

    for index in ranked_indices:

        # Ignore chunks with zero keyword relevance
        if scores[index] <= 0:
            continue

        output.append({
            "chunk_id": chunk_ids[index],
            "text": corpus[index],
            "metadata": metadata_list[index],
            "bm25_score": float(scores[index])
        })

        if len(output) >= top_k:
            break

    return output


# ==========================================
# 7. HYBRID RETRIEVAL USING RRF
# ==========================================

def build_hybrid_results(
    semantic_results,
    keyword_results
):

    combined = {}

    # Semantic ranking
    for rank, result in enumerate(
        semantic_results,
        start=1
    ):

        chunk_id = result["chunk_id"]

        combined[chunk_id] = result.copy()

        combined[chunk_id]["rrf_score"] = (
            1 / (RRF_CONSTANT + rank)
        )

        combined[chunk_id]["semantic_rank"] = rank

        combined[chunk_id]["keyword_rank"] = (
            "Not retrieved"
        )

    # Keyword ranking
    for rank, result in enumerate(
        keyword_results,
        start=1
    ):

        chunk_id = result["chunk_id"]

        if chunk_id not in combined:

            combined[chunk_id] = result.copy()

            combined[chunk_id]["rrf_score"] = 0

            combined[chunk_id]["semantic_rank"] = (
                "Not retrieved"
            )

        combined[chunk_id]["rrf_score"] += (
            1 / (RRF_CONSTANT + rank)
        )

        combined[chunk_id]["keyword_rank"] = rank

    normal_results = sorted(
        combined.values(),
        key=lambda item: item["rrf_score"],
        reverse=True
    )

    return combined, normal_results



# ==========================================
# 8. DESTINATION-AWARE RERANKING
# ==========================================

# Sri Lankan district names used to identify the destination
# mentioned in a user's question.
DESTINATION_PATTERN = re.compile(
    r"\b("
    r"Kandy|Matale|Nuwara\s+Eliya|"
    r"Ampara|Batticaloa|Trincomalee|"
    r"Anuradhapura|Polonnaruwa|"
    r"Kurunegala|Puttalam|"
    r"Jaffna|Mannar|Mullaitivu|Vavuniya|"
    r"Kegalle|Ratnapura|"
    r"Galle|Hambantota|Matara|"
    r"Badulla|Colombo|Gampaha"
    r")\b",
    re.IGNORECASE
)

ATTRACTION_INTENT_PATTERN = re.compile(
    r"\b("
    r"attraction|attractions|"
    r"places\s+to\s+visit|"
    r"things\s+to\s+do|"
    r"tourist\s+sites|"
    r"places\s+of\s+interest|"
    r"sightseeing|landmarks|heritage\s+sites"
    r")\b",
    re.IGNORECASE
)

ATTRACTION_CONTENT_PATTERN = re.compile(
    r"\b("
    r"temple|vihara|waterfall|mountain|viewpoint|"
    r"biodiversity|heritage|museum|fort|"
    r"national\s+park|sanctuary|beach|"
    r"trekking|hiking|category|location"
    r")\b",
    re.IGNORECASE
)


def extract_destination(question):
    """Return the first recognized Sri Lankan district in a question."""
    match = DESTINATION_PATTERN.search(question)

    if match:
        return re.sub(r"\s+", " ", match.group(1).lower())

    return None


def calculate_reranking_score(result, destination, attraction_intent):
    """Calculate a lightweight relevance bonus for destination queries."""
    text = result.get("text", "")
    metadata = result.get("metadata") or {}

    score = 0.0

    if destination:
        destination_pattern = re.compile(
            rf"\b{re.escape(destination)}\b",
            re.IGNORECASE
        )

        destination_matches = len(
            destination_pattern.findall(text)
        )

        if destination_matches:
            score += 3.0
            score += min(destination_matches, 5) * 0.5

    if attraction_intent:
        if ATTRACTION_CONTENT_PATTERN.search(text):
            score += 2.0

        category_count = len(
            re.findall(r"(?im)^\s*Category\s*:", text)
        )
        location_count = len(
            re.findall(r"(?im)^\s*Location\s*:", text)
        )

        score += min(category_count, 5) * 1.0
        score += min(location_count, 5) * 1.0

        heading_count = len(
            re.findall(
                r"(?im)^\s*\d+(?:\.\d+)?\s+[A-Z][A-Z\s]+$",
                text
            )
        )
        score += min(heading_count, 5) * 0.75

    source_folder = str(
        metadata.get("source_folder", "")
    ).lower()

    document_id = str(
        metadata.get("document_id", "")
    ).lower()

    if source_folder == "knowledge":
        score += 2.0

    if "knowledge" in document_id:
        score += 1.0

    return score


def rerank_results(question, results):
    """
    Apply destination-aware reranking to ordinary hybrid results.
    Questions without a recognized destination retain their RRF order.
    """
    if not results:
        return results

    destination = extract_destination(question)

    if not destination:
        return results

    attraction_intent = bool(
        ATTRACTION_INTENT_PATTERN.search(question)
    )

    reranked_results = []

    for original_rank, result in enumerate(results, start=1):
        updated_result = result.copy()

        reranking_score = calculate_reranking_score(
            updated_result,
            destination,
            attraction_intent
        )

        updated_result["original_rrf_rank"] = original_rank
        updated_result["reranking_score"] = reranking_score

        # The bonus is deliberately added separately to the RRF score.
        # It is a heuristic to be evaluated against the retrieval dataset.
        updated_result["final_score"] = (
            updated_result.get("rrf_score", 0.0)
            + reranking_score * 0.001
        )

        reranked_results.append(updated_result)

    reranked_results.sort(
        key=lambda item: item["final_score"],
        reverse=True
    )

    return reranked_results


# ==========================================
# 8. SELECT DOCUMENT FOR TABLE RETRIEVAL
# ==========================================

def select_table_document(
    table_anchors,
    requested_tables
):

    candidate_document_ids = set()

    for anchor in table_anchors:

        document_id = anchor["metadata"].get(
            "document_id"
        )

        if document_id:
            candidate_document_ids.add(document_id)

    if not candidate_document_ids:
        return None, None

    best_document = None
    best_chunks = None
    best_score = None

    for document_id in candidate_document_ids:

        document_chunks = get_document_chunks(
            document_id
        )

        found_tables = set()

        for chunk in document_chunks:

            for heading in find_table_headings(
                chunk["text"]
            ):

                if heading["table_id"] in requested_tables:

                    found_tables.add(
                        heading["table_id"]
                    )

        coverage = len(found_tables)

        candidate_scores = [
            anchor["rrf_score"]
            for anchor in table_anchors
            if anchor["metadata"].get("document_id")
            == document_id
        ]

        best_candidate_score = max(
            candidate_scores,
            default=0
        )

        score = (
            coverage,
            best_candidate_score
        )

        if best_score is None or score > best_score:

            best_score = score
            best_document = document_id
            best_chunks = document_chunks

    return best_document, best_chunks


# ==========================================
# 9. RETRIEVE COMPLETE REQUESTED TABLES
# ==========================================

def retrieve_complete_tables(
    document_chunks,
    requested_tables
):

    table_results = {}

    for requested_table in requested_tables:

        # Find the primary table heading
        primary_anchor_index = None
        primary_heading_position = None

        for index, chunk in enumerate(document_chunks):

            headings = find_table_headings(
                chunk["text"]
            )

            for heading in headings:

                if (
                    heading["table_id"] == requested_table
                    and not heading["is_continuation"]
                ):

                    primary_anchor_index = index

                    primary_heading_position = (
                        heading["position"]
                    )

                    break

            if primary_anchor_index is not None:
                break

        if primary_anchor_index is None:

            print(
                f"Warning: Table {requested_table} "
                "was not found as a primary heading."
            )

            continue

        # Retrieve consecutive chunks containing the table
        for index in range(
            primary_anchor_index,
            len(document_chunks)
        ):

            chunk = document_chunks[index]

            text = chunk["text"]

            # Remove content before the primary heading
            if index == primary_anchor_index:

                text = text[
                    primary_heading_position:
                ]

            headings = find_table_headings(text)

            # Find the beginning of another table
            different_table_positions = [
                heading["position"]
                for heading in headings
                if heading["table_id"] != requested_table
            ]

            # Remove the next table and everything after it
            if different_table_positions:

                text = text[
                    :min(different_table_positions)
                ]

            # Save the relevant table content
            if text.strip():

                chunk_id = chunk["chunk_id"]

                if chunk_id not in table_results:

                    table_results[chunk_id] = {
                        **chunk,
                        "text": text.strip(),
                        "rrf_score": 0,
                        "semantic_rank": "Not retrieved",
                        "keyword_rank": "Not retrieved",
                        "table_match": (
                            index == primary_anchor_index
                        ),
                        "table_context_match": (
                            index != primary_anchor_index
                        ),
                        "table_id": requested_table
                    }

            # Stop when the Total row is reached
            total_row_found = re.search(
                r"(?im)^\s*total\b",
                text
            )

            if total_row_found:
                break

            # Stop if another table started in this chunk
            if different_table_positions:
                break

    return table_results


# ==========================================
# 10. MAIN RETRIEVAL FUNCTION
# ==========================================

def retrieve_documents(question, top_k=TOP_K):

    if not isinstance(question, str) or not question.strip():

        raise ValueError(
            "Please enter a valid question."
        )

    if not isinstance(top_k, int) or top_k < 1:

        raise ValueError(
            "top_k must be a positive integer."
        )

    # Semantic and keyword retrieval
    semantic_results = semantic_search(question)

    keyword_results = keyword_search(question)

    combined, normal_results = build_hybrid_results(
        semantic_results,
        keyword_results
    )

    # Detect requested tables
    requested_tables = extract_requested_tables(
        question
    )

    # Apply destination-aware reranking to ordinary queries.
    # Table-aware queries continue through the existing table pipeline.
    if not requested_tables:

        reranked_results = rerank_results(
            question,
            normal_results
        )

        return reranked_results[:top_k]

    print("\nTable-aware ranking enabled.")

    print(
        "Requested tables:",
        ", ".join(requested_tables)
    )

    # Find actual table headings in hybrid candidates
    table_anchors = []

    for result in combined.values():

        headings = find_table_headings(
            result["text"]
        )

        if any(
            heading["table_id"] in requested_tables
            and not heading["is_continuation"]
            for heading in headings
        ):

            table_anchors.append(result)

    if not table_anchors:

        print(
            "\nRequested table headings were not "
            "found in hybrid candidates."
        )

        print("Using destination-aware reranking on normal results.")

        reranked_results = rerank_results(
            question,
            normal_results
        )

        return reranked_results[:top_k]

    # Select the document containing the requested tables
    selected_document, document_chunks = (
        select_table_document(
            table_anchors,
            requested_tables
        )
    )

    if not selected_document or not document_chunks:

        print(
            "\nCould not select a document "
            "for table retrieval."
        )

        reranked_results = rerank_results(
            question,
            normal_results
        )
        return reranked_results[:top_k]

    print(
        "Selected document:",
        selected_document
    )

    # Check available requested tables
    available_tables = set()

    for chunk in document_chunks:

        for heading in find_table_headings(
            chunk["text"]
        ):

            if heading["table_id"] in requested_tables:

                available_tables.add(
                    heading["table_id"]
                )

    missing_tables = (
        set(requested_tables) - available_tables
    )

    if missing_tables:

        print(
            "Warning: These requested tables "
            "were not found:",
            sorted(missing_tables)
        )

    # Retrieve complete table content
    table_results = retrieve_complete_tables(
        document_chunks,
        requested_tables
    )

    if not table_results:

        print(
            "\nNo complete table content was retrieved."
        )

        return normal_results[:top_k]

    print(
        "\nRetrieved table chunks:",
        len(table_results)
    )

    for result in table_results.values():

        print(
            result["chunk_id"],
            "-> Table",
            result["table_id"]
        )

    # Merge table results with hybrid scores
    prioritized_table_results = []

    for chunk_id, result in table_results.items():

        if chunk_id in combined:

            hybrid_result = combined[chunk_id].copy()

            hybrid_result.update({
                "text": result["text"],
                "table_match": result["table_match"],
                "table_context_match": (
                    result["table_context_match"]
                ),
                "table_id": result["table_id"]
            })

            prioritized_table_results.append(
                hybrid_result
            )

        else:

            prioritized_table_results.append(
                result
            )

    # Sort table chunks by document order
    prioritized_table_results.sort(
        key=lambda item: int(
            item["metadata"]["chunk_number"]
        )
    )

    # Add normal RRF results without duplicates
    final_results = list(
        prioritized_table_results
    )

    existing_ids = {
        result["chunk_id"]
        for result in final_results
    }

    for result in normal_results:

        if result["chunk_id"] not in existing_ids:

            normal_result = result.copy()

            normal_result["table_match"] = False

            normal_result["table_context_match"] = False

            normal_result["table_id"] = None

            final_results.append(normal_result)

            existing_ids.add(
                result["chunk_id"]
            )

    # Preserve all requested table chunks
    result_limit = max(
        top_k,
        len(prioritized_table_results)
    )

    return final_results[:result_limit]


# ==========================================
# 11. DISPLAY RETRIEVAL RESULTS
# ==========================================

def display_results(results):

    print("\n" + "=" * 65)

    print("HYBRID RETRIEVAL RESULTS")

    print("=" * 65)

    if not results:

        print("No documents retrieved.")

        return

    for rank, result in enumerate(
        results,
        start=1
    ):

        print(f"\nResult {rank}")

        print("-" * 65)

        print(
            "Chunk ID:",
            result["chunk_id"]
        )

        print(
            "Source:",
            result["metadata"].get("source_file")
        )

        print(
            "Chunk Number:",
            result["metadata"].get("chunk_number")
        )

        print(
            "Hybrid Score:",
            round(result.get("rrf_score", 0), 5)
        )

        if "reranking_score" in result:
            print(
                "Destination Reranking Score:",
                round(result.get("reranking_score", 0), 3)
            )

            print(
                "Final Score:",
                round(result.get("final_score", 0), 5)
            )

        print(
            "Semantic Rank:",
            result.get("semantic_rank", "Not retrieved")
        )

        print(
            "Keyword Rank:",
            result.get("keyword_rank", "Not retrieved")
        )

        print(
            "Table ID:",
            result.get("table_id")
        )

        print(
            "Table Match:",
            result.get("table_match", False)
        )

        print(
            "Table Context Match:",
            result.get("table_context_match", False)
        )

        print("\nRetrieved Text:")

        print(result["text"])

    print("\n" + "=" * 65)


# ==========================================
# 12. MAIN PROGRAM
# ==========================================

def main():

    print("\nCEYLONOVA V5 HYBRID RAG RETRIEVER")

    while True:

        question = input(
            "\nEnter your question (or type 'exit'): "
        )

        if question.strip().lower() == "exit":

            print("Exiting retrieval system...")

            break

        try:

            results = retrieve_documents(
                question,
                top_k=TOP_K
            )

            display_results(results)

        except Exception as error:

            print("\nRetrieval error:", error)


if __name__ == "__main__":

    main()
