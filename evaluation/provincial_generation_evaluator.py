
import os
import sys
import json
import time
import re
import csv
from pathlib import Path

from dotenv import load_dotenv
from google import genai


# =====================================================
# 1. PROJECT CONFIGURATION
# =====================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

load_dotenv(PROJECT_ROOT / ".env")

DATASET_PATH = (
    PROJECT_ROOT
    / "evaluation"
    / "provincial_evaluation_dataset.json"
)

RESULTS_PATH = (
    PROJECT_ROOT
    / "evaluation"
    / "provincial_generation_results.csv"
)

SUMMARY_PATH = (
    PROJECT_ROOT
    / "evaluation"
    / "provincial_generation_summary.json"
)

MODEL_NAME = "gemini-3.5-flash"

TOP_K = 5
MAX_RETRIES = 3
REQUEST_DELAY = 4

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError("GEMINI_API_KEY not found in .env file.")

client = genai.Client(api_key=api_key)


# =====================================================
# 2. IMPORT ANSWER GENERATOR
# =====================================================

from answer_generator import generate_answer_with_details


# =====================================================
# 3. QUOTA ERROR HANDLING
# =====================================================

class GeminiQuotaExceededError(Exception):
    """Raised when the Gemini API quota is exhausted."""
    pass


def is_quota_error(error):

    error_message = str(error).lower()

    quota_indicators = [
        "resource_exhausted",
        "quota exceeded",
        "generate_content_free_tier_requests",
        "requests per day limit exceeded",
        "429"
    ]

    return any(
        indicator in error_message
        for indicator in quota_indicators
    )


# =====================================================
# 4. LOAD EVALUATION DATASET
# =====================================================

def load_dataset():

    if not DATASET_PATH.exists():
        raise FileNotFoundError(
            f"Dataset not found: {DATASET_PATH}"
        )

    with open(
        DATASET_PATH,
        "r",
        encoding="utf-8"
    ) as file:

        dataset = json.load(file)

    print(
        f"Loaded {len(dataset)} evaluation questions."
    )

    return dataset


# =====================================================
# 5. LOAD PREVIOUSLY COMPLETED RESULTS
# =====================================================

def load_existing_results():

    if not RESULTS_PATH.exists():

        print(
            "No previous results found. "
            "Starting a new evaluation."
        )

        return []

    with open(
        RESULTS_PATH,
        "r",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        reader = csv.DictReader(file)

        existing_results = list(reader)

    # Remove duplicate question IDs if any exist.
    # Keep the most recent record for each question.

    unique_results = {}

    for record in existing_results:

        question_id = record.get("question_id")

        if question_id:
            unique_results[question_id] = record

    results = list(unique_results.values())

    print(
        f"Loaded {len(results)} previously evaluated questions."
    )

    return results


# =====================================================
# 6. GENERATE EVALUATION PROMPT
# =====================================================

def build_evaluation_prompt(
    question,
    expected_points,
    answerability,
    context,
    answer
):

    prompt = f"""
You are an independent evaluator of a Retrieval-Augmented
Generation (RAG) tourism chatbot.

Evaluate the generated answer using the supplied information.

QUESTION:
{question}

EXPECTED ANSWER POINTS:
{json.dumps(expected_points, indent=2)}

EXPECTED ANSWERABILITY:
{answerability}

RETRIEVED CONTEXT:
{context}

GENERATED ANSWER:
{answer}

EVALUATION INSTRUCTIONS:

1. ANSWER CORRECTNESS

Evaluate whether the answer covers the expected answer points.

Consider factual accuracy, important information and
whether the answer addresses the question.

2. FAITHFULNESS

Check whether claims in the generated answer are supported
by the retrieved context.

Penalize unsupported factual claims.

3. CONTEXT RELEVANCE

Determine whether the retrieved context contains information
relevant to answering the question.

4. HALLUCINATION RISK

Identify claims that are invented, unsupported, misleading
or inconsistent with the retrieved context.

5. ANSWERABILITY HANDLING

For answerable questions:
The chatbot should provide an answer supported by context.

For questions marked absent:
The chatbot should clearly explain that the information
is unavailable in the retrieved documents.

It must not invent or guess an answer.

SCORING:

Give each metric a score from 0 to 100.

Higher scores indicate better performance.

For hallucination risk:
0 means no detected hallucination.
100 means severe hallucination.

IMPORTANT:

- Use only the supplied context and expected answer points.
- Do not reward unsupported claims simply because they
  might be generally true.
- Do not penalize an answer for omitting minor details
  that are not necessary to answer the question.
- For absent questions, evaluate whether the chatbot
  appropriately acknowledges the limitation.
- Explain the scores briefly.
- Do not invent evidence.

RETURN ONLY VALID JSON:

{{
    "answer_correctness": 0,
    "faithfulness": 0,
    "context_relevance": 0,
    "hallucination_risk": 0,
    "answerability_handling": 0,
    "covered_points": [],
    "missing_points": [],
    "unsupported_claims": [],
    "evaluation_reason": ""
}}
"""

    return prompt


# =====================================================
# 7. CALL GEMINI EVALUATOR
# =====================================================

def evaluate_with_gemini(prompt):

    for attempt in range(MAX_RETRIES):

        try:

            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=prompt
            )

            if not response.text:
                raise ValueError(
                    "Gemini returned an empty evaluation."
                )

            response_text = response.text.strip()

            # Remove Markdown JSON fences if present

            response_text = re.sub(
                r"^```(?:json)?\s*",
                "",
                response_text
            )

            response_text = re.sub(
                r"\s*```$",
                "",
                response_text
            )

            evaluation = json.loads(response_text)

            required_fields = [
                "answer_correctness",
                "faithfulness",
                "context_relevance",
                "hallucination_risk",
                "answerability_handling",
                "covered_points",
                "missing_points",
                "unsupported_claims",
                "evaluation_reason"
            ]

            for field in required_fields:

                if field not in evaluation:
                    raise ValueError(
                        f"Missing evaluation field: {field}"
                    )

            score_fields = [
                "answer_correctness",
                "faithfulness",
                "context_relevance",
                "hallucination_risk",
                "answerability_handling"
            ]

            for field in score_fields:

                score = float(evaluation[field])

                if not 0 <= score <= 100:
                    raise ValueError(
                        f"Invalid score for {field}"
                    )

                evaluation[field] = score

            return evaluation

        except Exception as error:

            # Stop immediately if daily quota is exhausted

            if is_quota_error(error):

                raise GeminiQuotaExceededError(
                    f"Gemini daily quota exhausted: {error}"
                ) from error

            if attempt < MAX_RETRIES - 1:

                wait_time = 2 ** (attempt + 1)

                print(
                    f"Evaluation failed: {error}"
                )

                print(
                    f"Retrying in {wait_time} seconds..."
                )

                time.sleep(wait_time)

            else:
                raise


# =====================================================
# 8. EVALUATE ONE QUESTION
# =====================================================

def evaluate_question(item):

    question_id = item["question_id"]
    question = item["question"]

    print("\n" + "=" * 65)
    print(f"Evaluating {question_id}")
    print(question)
    print("=" * 65)

    # Generate the actual chatbot answer

    print("\nGenerating chatbot answer...")

    try:

        result = generate_answer_with_details(
            question,
            top_k=TOP_K
        )

    except Exception as error:

        if is_quota_error(error):

            raise GeminiQuotaExceededError(
                f"Gemini quota exhausted during answer generation: {error}"
            ) from error

        raise

    answer = result["answer"]
    context = result["context"]
    retrieved_chunks = result["retrieved_chunks"]

    expected_points = item.get(
        "expected_answer_points",
        []
    )

    answerability = item.get(
        "answerability",
        "present"
    )

    # Extract retrieved document names

    retrieved_documents = []

    for chunk in retrieved_chunks:

        metadata = chunk.get("metadata", {})

        document = metadata.get(
            "document_id",
            "Unknown"
        )

        if document not in retrieved_documents:
            retrieved_documents.append(document)

    # Build evaluation prompt

    evaluation_prompt = build_evaluation_prompt(
        question=question,
        expected_points=expected_points,
        answerability=answerability,
        context=context,
        answer=answer
    )

    # Evaluate generated answer

    print("\nEvaluating generated answer...")

    evaluation = evaluate_with_gemini(
        evaluation_prompt
    )

    record = {

        "question_id": question_id,

        "question": question,

        "answerability": answerability,

        "retrieved_documents": json.dumps(
            retrieved_documents
        ),

        "answer": answer,

        "answer_correctness": evaluation[
            "answer_correctness"
        ],

        "faithfulness": evaluation[
            "faithfulness"
        ],

        "context_relevance": evaluation[
            "context_relevance"
        ],

        "hallucination_risk": evaluation[
            "hallucination_risk"
        ],

        "answerability_handling": evaluation[
            "answerability_handling"
        ],

        "covered_points": json.dumps(
            evaluation["covered_points"]
        ),

        "missing_points": json.dumps(
            evaluation["missing_points"]
        ),

        "unsupported_claims": json.dumps(
            evaluation["unsupported_claims"]
        ),

        "evaluation_reason": evaluation[
            "evaluation_reason"
        ]

    }

    print("\nGENERATED ANSWER:")
    print(answer)

    print("\nEVALUATION SCORES:")

    for metric in [
        "answer_correctness",
        "faithfulness",
        "context_relevance",
        "hallucination_risk",
        "answerability_handling"
    ]:

        print(
            f"{metric}: {evaluation[metric]}"
        )

    return record


# =====================================================
# 9. SAVE RESULTS TO CSV
# =====================================================

def save_results(results):

    if not results:

        print("No results to save.")
        return

    fieldnames = [
        "question_id",
        "question",
        "answerability",
        "retrieved_documents",
        "answer",
        "answer_correctness",
        "faithfulness",
        "context_relevance",
        "hallucination_risk",
        "answerability_handling",
        "covered_points",
        "missing_points",
        "unsupported_claims",
        "evaluation_reason"
    ]

    with open(
        RESULTS_PATH,
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )

        writer.writeheader()
        writer.writerows(results)

    print(
        f"\nResults saved to: {RESULTS_PATH}"
    )


# =====================================================
# 10. CALCULATE SUMMARY METRICS
# =====================================================

def calculate_summary(results, total_dataset_questions):

    metrics = [
        "answer_correctness",
        "faithfulness",
        "context_relevance",
        "hallucination_risk",
        "answerability_handling"
    ]

    summary = {

        "total_dataset_questions": total_dataset_questions,

        "total_questions": len(results),

        "remaining_questions": max(
            0,
            total_dataset_questions - len(results)
        ),

        "answerable_questions": sum(
            1 for item in results
            if item["answerability"] == "present"
        ),

        "unanswerable_questions": sum(
            1 for item in results
            if item["answerability"] == "absent"
        ),

        "average_scores": {}

    }

    for metric in metrics:

        values = [
            float(item[metric])
            for item in results
        ]

        summary["average_scores"][metric] = round(
            sum(values) / len(values),
            2
        ) if values else 0

    # Save summary

    with open(
        SUMMARY_PATH,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            summary,
            file,
            indent=4
        )

    return summary


# =====================================================
# 11. MAIN EVALUATION
# =====================================================

def main():

    print("\n" + "=" * 65)
    print("CEYLONOVA PROVINCIAL GENERATION EVALUATION")
    print("=" * 65)

    dataset = load_dataset()

    # Load previously completed results

    results = load_existing_results()

    # Keep only results belonging to the current dataset

    dataset_ids = {
        item["question_id"]
        for item in dataset
    }

    results = [
        record
        for record in results
        if record.get("question_id") in dataset_ids
    ]

    completed_ids = {
        record["question_id"]
        for record in results
    }

    print("\nEVALUATION PROGRESS")
    print("-" * 65)

    print(f"Total questions: {len(dataset)}")

    print(f"Already completed: {len(completed_ids)}")

    print(
        f"Remaining questions: "
        f"{len(dataset) - len(completed_ids)}"
    )

    # Stop if all questions have already been evaluated

    if len(completed_ids) == len(dataset):

        print("\nAll questions have already been evaluated.")

        save_results(results)

        summary = calculate_summary(
            results,
            len(dataset)
        )

        print("\nFinal summary:")

        for metric, score in summary["average_scores"].items():

            print(f"{metric}: {score:.2f}/100")

        print("\nGeneration evaluation already completed!")

        return

    quota_exhausted = False

    # Process questions that have not been evaluated

    for index, item in enumerate(dataset):

        question_id = item["question_id"]

        # Skip previously completed questions

        if question_id in completed_ids:

            print(
                f"\nSkipping {question_id} - already evaluated."
            )

            continue

        try:

            record = evaluate_question(item)

            results.append(record)

            completed_ids.add(question_id)

            # Save progress immediately after each success

            save_results(results)

            print(
                f"\nProgress: {len(completed_ids)}/{len(dataset)}"
            )

            if len(completed_ids) < len(dataset):

                time.sleep(REQUEST_DELAY)

        except Exception as error:

            # Stop if Gemini daily quota is exhausted

            if is_quota_error(error):

                print("\n" + "=" * 65)
                print("GEMINI DAILY QUOTA EXHAUSTED")
                print("=" * 65)

                print(error)

                print("\nStopping evaluation safely.")

                print(
                    "Previously completed results "
                    "will be preserved."
                )

                quota_exhausted = True

                break

            # Handle other question-specific errors

            print(
                f"\nFailed to evaluate {question_id}: {error}"
            )

            print(
                "Continuing with the next question..."
            )

    # Save all completed results

    if not results:

        print("\nNo questions were evaluated.")
        return

    save_results(results)

    # Calculate summary using all completed questions

    summary = calculate_summary(
        results,
        len(dataset)
    )

    # Display final summary

    print("\n" + "=" * 65)
    print("PROVINCIAL GENERATION EVALUATION SUMMARY")
    print("=" * 65)

    print(
        "Total dataset questions:",
        summary["total_dataset_questions"]
    )

    print(
        "Successfully evaluated:",
        summary["total_questions"]
    )

    print(
        "Remaining questions:",
        summary["remaining_questions"]
    )

    print(
        "Answerable questions:",
        summary["answerable_questions"]
    )

    print(
        "Unanswerable questions:",
        summary["unanswerable_questions"]
    )

    print("\nAVERAGE METRICS")

    for metric, score in summary["average_scores"].items():

        print(
            f"{metric}: {score:.2f}/100"
        )

    print("\nSummary saved to:")
    print(SUMMARY_PATH)

    # Display completion status

    if quota_exhausted:

        print(
            "\nEvaluation paused because of Gemini quota limits."
        )

        print(
            "Run this script again after the quota resets."
        )

        print(
            "Previously completed questions will be skipped."
        )

    elif len(completed_ids) == len(dataset):

        print(
            "\nAll evaluation questions completed successfully!"
        )

    else:

        print(
            "\nEvaluation stopped with some questions remaining."
        )

    print("\nGeneration evaluation finished!")


# =====================================================
# 12. RUN PROGRAM
# =====================================================

if __name__ == "__main__":

    main()
