
import os
import time

from dotenv import load_dotenv
from google import genai


from .retriever import retrieve_documents


# ==========================================
# 1. CONFIGURATION
# ==========================================

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise RuntimeError(
        "GEMINI_API_KEY environment variable is not configured."
    )

client = genai.Client(api_key=api_key)

MODEL_NAME = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash"
)

MAX_RETRIES = 3

TOP_K = 5



# ==========================================
# 2. BUILD CONTEXT FROM RETRIEVED CHUNKS
# ==========================================

def build_context(retrieved_chunks):

    context_parts = []

    for chunk in retrieved_chunks:

        metadata = chunk.get("metadata", {})

        source = metadata.get(
            "source_file",
            "Unknown source"
        )

        document_id = metadata.get(
            "document_id",
            "Unknown document"
        )

        chunk_id = chunk.get(
            "chunk_id",
            "Unknown chunk"
        )

        chunk_number = metadata.get(
            "chunk_number",
            "Unknown"
        )

        content = chunk.get(
            "text",
            ""
        )

        if not content.strip():
            continue

        context_parts.append(
            f"""
Source Document: {source}
Document ID: {document_id}
Chunk ID: {chunk_id}
Chunk Number: {chunk_number}

Content:
{content}
"""
        )

    return "\n\n".join(context_parts)


# ==========================================
# 3. CONSTRUCT GEMINI PROMPT
# ==========================================

def build_prompt(question, context):

    prompt = f"""
You are a helpful and accurate Sri Lankan tourism
information assistant.

Your task is to answer the user's question using
ONLY the information provided in the retrieved context.

IMPORTANT INSTRUCTIONS:

1. Use only information supported by the supplied context.

2. Do not invent facts, figures, explanations,
   statistics, or references.

3. If the context does not contain enough information,
   clearly explain what information is missing.

4. Provide clear, accurate, informative and well-organized
   answers.

5. Preserve numerical values exactly as they appear
   in the source documents.

6. For questions involving tables, carefully identify
   the relevant table headings, column headings,
   rows and numerical values.

7. When comparing tables, compare the requested values
   directly and calculate differences only when the
   supplied figures support the calculation.

8. Retrieved chunks may contain overlapping text.
   Treat repeated rows or sentences as duplicate context.
   Do not count or report them twice.

9. If different sources or tables report conflicting
   figures, clearly present each reported figure and
   explain the difference. Do not assume which figure
   is correct or invent a reason for the discrepancy.

10. Include source document names and relevant chunk IDs
    for the information used in your answer.

11. Only cite source documents and chunk IDs that
    actually appear in the supplied context.

12. Do not claim that information is unavailable if
    it is present in the supplied context.

ANSWER FORMAT:

- Use headings when appropriate.
- Use bullet points for important findings.
- Use tables when comparing numerical information.
- Keep the explanation relevant to the question.
- Include source references at the end of the answer.

RETRIEVED CONTEXT:

{context}

USER QUESTION:

{question}

GENERATED ANSWER:
"""

    return prompt


# ==========================================
# 4. GENERATE ANSWER WITH DETAILS
# ==========================================

def generate_answer_with_details(question, top_k=TOP_K):

    if not isinstance(question, str) or not question.strip():

        raise ValueError(
            "Please enter a valid question."
        )

    # --------------------------------------
    # RETRIEVE RELEVANT DOCUMENT CHUNKS
    # --------------------------------------

    print("\nRetrieving relevant documents...")

    retrieved_chunks = retrieve_documents(
        question,
        top_k=top_k
    )

    if not retrieved_chunks:

        answer = (
            "I could not find relevant information "
            "in the Sri Lankan tourism documents."
        )

        return {
            "question": question,
            "retrieved_chunks": [],
            "context": "",
            "answer": answer
        }

    print(
        f"\nRetrieved {len(retrieved_chunks)} chunks."
    )

    # --------------------------------------
    # DISPLAY RETRIEVED CHUNKS FOR DEBUGGING
    # --------------------------------------

    print("\nRETRIEVED CHUNKS FOR DEBUGGING")

    print("=" * 65)

    for chunk in retrieved_chunks:

        metadata = chunk.get(
            "metadata",
            {}
        )

        print(
            "Chunk ID:",
            chunk.get("chunk_id")
        )

        print(
            "Source:",
            metadata.get("source_file")
        )

        print(
            "Chunk Number:",
            metadata.get("chunk_number")
        )

        print(
            "Table ID:",
            chunk.get("table_id")
        )

        print("Content:")

        print(
            chunk.get("text", "")[:1000]
        )

        print("-" * 65)

    # --------------------------------------
    # BUILD CONTEXT
    # --------------------------------------

    print("\nBuilding context...")

    context = build_context(
        retrieved_chunks
    )

    if not context.strip():

        answer = (
            "Relevant documents were retrieved, "
            "but their content was empty."
        )

        return {
            "question": question,
            "retrieved_chunks": retrieved_chunks,
            "context": "",
            "answer": answer
        }

    print(
        "Context length:",
        len(context),
        "characters"
    )

    # --------------------------------------
    # BUILD PROMPT
    # --------------------------------------

    prompt = build_prompt(
        question,
        context
    )

    # --------------------------------------
    # GENERATE ANSWER WITH RETRIES
    # --------------------------------------

    print("\nGenerating answer using Gemini...")

    for attempt in range(MAX_RETRIES):

        try:

            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=prompt
            )

            if not response.text:

                raise ValueError(
                    "Gemini returned an empty response."
                )

            answer = response.text.strip()

            return {
                "question": question,
                "retrieved_chunks": retrieved_chunks,
                "context": context,
                "answer": answer
            }

        except Exception as error:

            error_message = str(error).upper()

            temporary_error = any(
                code in error_message
                for code in [
                    "429",
                    "500",
                    "502",
                    "503",
                    "504",
                    "UNAVAILABLE",
                    "RESOURCE_EXHAUSTED",
                    "INTERNAL",
                    "DEADLINE_EXCEEDED",
                    "TIMEOUT"
                ]
            )

            if (
                temporary_error
                and attempt < MAX_RETRIES - 1
            ):

                wait_time = 2 ** (attempt + 1)

                print(
                    "\nGemini temporarily unavailable."
                )

                print(
                    f"Attempt {attempt + 1} "
                    f"of {MAX_RETRIES} failed."
                )

                print(
                    f"Retrying in {wait_time} seconds..."
                )

                time.sleep(wait_time)

            else:

                raise


# ==========================================
# 5. NORMAL ANSWER FUNCTION
# ==========================================

def generate_answer(question, top_k=TOP_K):

    result = generate_answer_with_details(
        question,
        top_k=top_k
    )

    return result["answer"]


# ==========================================
# 6. INTERACTIVE MAIN PROGRAM
# ==========================================

def main():

    print("\n" + "=" * 65)

    print("SRI LANKA TOURISM RAG ANSWER GENERATOR")

    print("=" * 65)

    print(
        "\nModel:",
        MODEL_NAME
    )

    print(
        "Type 'exit' to close the application."
    )

    while True:

        question = input(
            "\nEnter your question: "
        )

        if question.strip().lower() == "exit":

            print(
                "\nExiting RAG answer generator..."
            )

            break

        if not question.strip():

            print(
                "Please enter a valid question."
            )

            continue

        try:

            answer = generate_answer(
                question,
                top_k=TOP_K
            )

            print("\nGENERATED ANSWER")

            print("=" * 65)

            print(answer)

            print("=" * 65)

        except Exception as error:

            print("\nANSWER GENERATION FAILED")

            print("-" * 65)

            print(
                "Error:",
                error
            )

            print("-" * 65)


# ==========================================
# 7. RUN APPLICATION
# ==========================================

if __name__ == "__main__":

    main()
