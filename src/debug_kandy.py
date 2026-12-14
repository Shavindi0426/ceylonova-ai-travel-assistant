
from retriever import (
    bm25,
    chunk_ids,
    corpus,
    tokenize,
    semantic_search,
    keyword_search,
    build_hybrid_results
)

question = "What are the main tourist attractions in Kandy, Sri Lanka?"
target_id = "DOC13_CHUNK4"

print("\n" + "=" * 70)
print("KANDY RETRIEVAL DIAGNOSTICS")
print("=" * 70)

# --------------------------------------------------
# 1. Check target chunk
# --------------------------------------------------

print("\n[1] TARGET CHUNK CHECK")
print("-" * 70)

if target_id not in chunk_ids:
    print(f"ERROR: {target_id} was not found in the BM25 corpus.")
    raise SystemExit

target_index = chunk_ids.index(target_id)
target_text = corpus[target_index]

print("Target chunk:", target_id)
print("Corpus index:", target_index)
print("Chunk length:", len(target_text))
print("\nTarget chunk content:\n")
print(target_text[:1500])

# --------------------------------------------------
# 2. Raw BM25 score
# --------------------------------------------------

print("\n[2] RAW BM25 DIAGNOSTICS")
print("-" * 70)

tokens = tokenize(question)
scores = bm25.get_scores(tokens)

target_score = float(scores[target_index])

print("Question:", question)
print("Question tokens:", tokens)
print("Target BM25 score:", round(target_score, 6))

# --------------------------------------------------
# 3. BM25 IDF values
# --------------------------------------------------

print("\n[3] BM25 IDF VALUES")
print("-" * 70)

for token in tokens:
    print(f"{token:<20} -> {bm25.idf.get(token, 'Not found')}")

# --------------------------------------------------
# 4. Target chunk token matches
# --------------------------------------------------

print("\n[4] TARGET CHUNK TOKEN MATCHES")
print("-" * 70)

target_tokens = set(tokenize(target_text))

for token in tokens:
    print(
        f"{token:<20} -> "
        f"{'MATCH' if token in target_tokens else 'NO MATCH'}"
    )

# --------------------------------------------------
# 5. Top 10 raw BM25 results
# --------------------------------------------------

print("\n[5] TOP 10 RAW BM25 RESULTS")
print("-" * 70)

ranked_indices = sorted(
    range(len(scores)),
    key=lambda i: scores[i],
    reverse=True
)

for rank, index in enumerate(ranked_indices[:10], start=1):
    print(
        f"{rank:>2}. {chunk_ids[index]} "
        f"| Score: {float(scores[index]):.6f}"
    )

target_bm25_rank = ranked_indices.index(target_index) + 1

print("\nTarget BM25 rank:", target_bm25_rank)

# --------------------------------------------------
# 6. Semantic retrieval
# --------------------------------------------------

print("\n[6] SEMANTIC SEARCH")
print("-" * 70)

semantic_results = semantic_search(
    question,
    top_k=250
)

semantic_target_rank = None

for rank, result in enumerate(semantic_results, start=1):
    if result["chunk_id"] == target_id:
        semantic_target_rank = rank
        print("Target semantic rank:", rank)
        print("Similarity:", result["similarity"])
        break

if semantic_target_rank is None:
    print("Target not found in semantic top 250.")

# --------------------------------------------------
# 7. Keyword retrieval
# --------------------------------------------------

print("\n[7] KEYWORD SEARCH")
print("-" * 70)

keyword_results = keyword_search(
    question,
    top_k=250
)

keyword_target_rank = None

for rank, result in enumerate(keyword_results, start=1):
    if result["chunk_id"] == target_id:
        keyword_target_rank = rank
        print("Target keyword rank:", rank)
        print("BM25 score:", result["bm25_score"])
        break

if keyword_target_rank is None:
    print("Target not found in keyword top 250.")

# --------------------------------------------------
# 8. Hybrid retrieval using RRF
# --------------------------------------------------

print("\n[8] HYBRID RRF RANK")
print("-" * 70)

combined, hybrid_results = build_hybrid_results(
    semantic_results,
    keyword_results
)

hybrid_target_rank = None

for rank, result in enumerate(hybrid_results, start=1):

    if result["chunk_id"] == target_id:

        hybrid_target_rank = rank

        print("Target hybrid rank:", rank)
        print("RRF score:", round(result["rrf_score"], 8))
        print("Semantic rank:", result["semantic_rank"])
        print("Keyword rank:", result["keyword_rank"])

        break

if hybrid_target_rank is None:
    print("Target not found in hybrid results.")

# --------------------------------------------------
# 9. Top 10 hybrid results
# --------------------------------------------------

print("\n[9] TOP 10 HYBRID RESULTS")
print("-" * 70)

for rank, result in enumerate(hybrid_results[:10], start=1):

    print(
        f"{rank:>2}. {result['chunk_id']} "
        f"| RRF: {result['rrf_score']:.8f} "
        f"| Semantic: {result.get('semantic_rank')} "
        f"| Keyword: {result.get('keyword_rank')}"
    )

# --------------------------------------------------
# 10. Final diagnostic summary
# --------------------------------------------------

print("\n" + "=" * 70)
print("FINAL DIAGNOSTIC SUMMARY")
print("=" * 70)

print("Target chunk:", target_id)
print("Raw BM25 score:", round(target_score, 6))
print("Raw BM25 rank:", target_bm25_rank)
print("Semantic rank:", semantic_target_rank)
print("Keyword rank:", keyword_target_rank)
print("Hybrid RRF rank:", hybrid_target_rank)

print("\nCurrent candidate limit: 250")

print("\n" + "=" * 70)
print("END OF DIAGNOSTICS")
print("=" * 70)
