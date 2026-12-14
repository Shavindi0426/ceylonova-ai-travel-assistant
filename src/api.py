
import csv
from pathlib import Path
from math import ceil
import os

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .answer_generator import generate_answer
from .database import Base, engine
from . import models

try:
    from .auth import router as auth_router
except ImportError:
    from auth import router as auth_router

try:
    from .chat_routes import router as chat_router
except ImportError:
    from chat_routes import router as chat_router


# ==========================================
# 1. INITIALIZE FASTAPI
# ==========================================

app = FastAPI(
    title="Sri Lanka Tourism RAG API",
    description=(
        "An AI-powered tourism information system "
        "with a tour guide directory."
    ),
    version="1.1.0"
)

app.include_router(auth_router)
app.include_router(chat_router)

# ==========================================
# DATABASE INITIALIZATION
# ==========================================

@app.on_event("startup")
def create_database_tables():
    Base.metadata.create_all(bind=engine)
    print("Database tables created successfully!")


# ==========================================
# CORS CONFIGURATION
# ==========================================

allowed_origins = [
    "http://localhost:3000",
    "http://localhost:5173",
]

frontend_url = os.getenv("FRONTEND_URL")

if frontend_url:
    allowed_origins.append(frontend_url.rstrip("/"))

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)



# ==========================================
# 3. DATASET CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

GUIDES_FILE = (
    BASE_DIR / "data" / "tour_guides_cleaned.csv"
)


# ==========================================
# 4. LOAD TOUR GUIDE DATASET
# ==========================================

def load_tour_guides():

    if not GUIDES_FILE.exists():

        raise HTTPException(
            status_code=503,
            detail="Tour guide dataset is not available."
        )

    try:

        with open(
            GUIDES_FILE,
            "r",
            encoding="utf-8-sig",
            newline=""
        ) as file:

            reader = csv.DictReader(file)

            guides = list(reader)

        return guides

    except (OSError, csv.Error) as error:

        raise HTTPException(
            status_code=500,
            detail=f"Failed to load tour guide dataset: {str(error)}"
        )


# ==========================================
# 5. REQUEST MODEL
# ==========================================

class QuestionRequest(BaseModel):

    question: str = Field(
        ...,
        min_length=1,
        description="User's tourism-related question"
    )


# ==========================================
# 6. ROOT ENDPOINT
# ==========================================

@app.get("/")
def home():

    return {
        "message": "Sri Lanka Tourism RAG API is running!",
        "status": "success"
    }


# ==========================================
# 7. HEALTH CHECK ENDPOINT
# ==========================================

@app.get("/health")
def health_check():

    return {
        "status": "healthy",
        "application": "Sri Lanka Tourism RAG System"
    }


# ==========================================
# 8. GET AND FILTER TOUR GUIDES
# ==========================================

@app.get("/guides")
def get_guides(

    district: str = None,

    language: str = None,

    guide_type: str = None,

    license_status: str = None,

    page: int = Query(default=1, ge=1),

    page_size: int = Query(default=20, ge=1, le=100)

):

    guides = load_tour_guides()

    filtered_guides = guides

    # --------------------------------------
    # FILTER BY DISTRICT
    # --------------------------------------

    if district:

        district_filter = district.strip().casefold()

        filtered_guides = [
            guide for guide in filtered_guides
            if district_filter in [
                item.strip().casefold()
                for item in guide.get(
                    "search_districts", ""
                ).split(",")
            ]
        ]

    # --------------------------------------
    # FILTER BY LANGUAGE
    # --------------------------------------

    if language:

        language_filter = language.strip().casefold()

        filtered_guides = [
            guide for guide in filtered_guides
            if language_filter in [
                item.strip().casefold()
                for item in guide.get(
                    "languages", ""
                ).split(",")
            ]
        ]

    # --------------------------------------
    # FILTER BY GUIDE TYPE
    # --------------------------------------

    if guide_type:

        type_filter = guide_type.strip().casefold()

        filtered_guides = [
            guide for guide in filtered_guides
            if guide.get(
                "guide_type", ""
            ).strip().casefold() == type_filter
        ]

    # --------------------------------------
    # FILTER BY LICENCE STATUS
    # --------------------------------------

    if license_status:

        status_filter = license_status.strip().casefold()

        filtered_guides = [
            guide for guide in filtered_guides
            if guide.get(
                "license_status", ""
            ).strip().casefold() == status_filter
        ]

    # --------------------------------------
    # PAGINATION
    # --------------------------------------

    total = len(filtered_guides)

    total_pages = ceil(total / page_size)

    start = (page - 1) * page_size

    end = start + page_size

    paginated_guides = filtered_guides[start:end]

    return {
        "status": "success",
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "guides": paginated_guides
    }


# ==========================================
# 9. GET INDIVIDUAL TOUR GUIDE
# ==========================================

@app.get("/guides/{guide_id}")
def get_guide(guide_id: str):

    guides = load_tour_guides()

    for guide in guides:

        if guide.get("guide_id") == guide_id:

            return {
                "status": "success",
                "guide": guide
            }

    raise HTTPException(
        status_code=404,
        detail="Tour guide not found."
    )


# ==========================================
# 10. QUESTION-ANSWER ENDPOINT
# ==========================================

@app.post("/ask")
def ask_question(request: QuestionRequest):

    try:

        question = request.question.strip()

        if not question:

            raise HTTPException(
                status_code=400,
                detail="Question cannot be empty."
            )

        answer = generate_answer(question)

        return {
            "question": question,
            "answer": answer,
            "status": "success"
        }

    except HTTPException:

        raise

    except Exception as error:

        raise HTTPException(
            status_code=500,
            detail=f"Answer generation failed: {str(error)}"
        )


# ==========================================
# 11. RUN APPLICATION
# ==========================================

if __name__ == "__main__":

    import uvicorn

    uvicorn.run(
        "api:app",
        host="127.0.0.1",
        port=8000,
        reload=True
    )
