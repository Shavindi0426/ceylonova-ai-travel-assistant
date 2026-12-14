
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import desc, func

try:
    from .database import get_db
    from .models import ChatSession, ChatMessage, User
    from .auth import get_current_user
    from .answer_generator import generate_answer
except ImportError:
    from database import get_db
    from models import ChatSession, ChatMessage, User
    from auth import get_current_user
    from answer_generator import generate_answer


router = APIRouter(
    prefix="/chats",
    tags=["Chat History"]
)


# ==========================================
# REQUEST MODEL
# ==========================================

class QuestionRequest(BaseModel):
    question: str = Field(min_length=1, max_length=10000)


# ==========================================
# CREATE NEW CHAT
# ==========================================

@router.post("/")
def create_chat(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    new_chat = ChatSession(
        user_id=current_user.id,
        title="New chat"
    )

    db.add(new_chat)
    db.commit()
    db.refresh(new_chat)

    return {
        "status": "success",
        "chat": {
            "id": new_chat.id,
            "title": new_chat.title,
            "created_at": new_chat.created_at,
            "updated_at": new_chat.updated_at
        }
    }


# ==========================================
# GET ALL CHATS FOR LOGGED-IN USER
# ==========================================

@router.get("/")
def get_user_chats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    chats = (
        db.query(ChatSession)
        .filter(ChatSession.user_id == current_user.id)
        .order_by(desc(ChatSession.updated_at))
        .all()
    )

    return {
        "status": "success",
        "total": len(chats),
        "chats": [
            {
                "id": chat.id,
                "title": chat.title,
                "created_at": chat.created_at,
                "updated_at": chat.updated_at
            }
            for chat in chats
        ]
    }


# ==========================================
# GET MESSAGES FROM A CHAT
# ==========================================

@router.get("/{chat_id}")
def get_chat_messages(
    chat_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    chat = (
        db.query(ChatSession)
        .filter(
            ChatSession.id == chat_id,
            ChatSession.user_id == current_user.id
        )
        .first()
    )

    if chat is None:
        raise HTTPException(
            status_code=404,
            detail="Chat not found."
        )

    return {
        "status": "success",
        "chat": {
            "id": chat.id,
            "title": chat.title,
            "created_at": chat.created_at,
            "updated_at": chat.updated_at
        },
        "messages": [
            {
                "id": message.id,
                "role": message.role,
                "content": message.content,
                "created_at": message.created_at
            }
            for message in sorted(
            chat.messages,
            key=lambda message: message.created_at
)
        ]
    }


# ==========================================
# ASK QUESTION AND SAVE BOTH MESSAGES
# ==========================================

@router.post("/{chat_id}/messages")
def send_chat_message(
    chat_id: int,
    request: QuestionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty."
        )

    chat = (
        db.query(ChatSession)
        .filter(
            ChatSession.id == chat_id,
            ChatSession.user_id == current_user.id
        )
        .first()
    )

    if chat is None:
        raise HTTPException(
            status_code=404,
            detail="Chat not found."
        )

    try:
        # Generate answer using existing RAG pipeline
        answer = generate_answer(question)

        # Save user question
        user_message = ChatMessage(
            session_id=chat.id,
            role="user",
            content=question
        )

        # Save AI response
        assistant_message = ChatMessage(
            session_id=chat.id,
            role="assistant",
            content=answer
        )

        db.add_all([
            user_message,
            assistant_message
        ])

        # Set title from the first question
        if chat.title == "New chat":
            chat.title = question[:60]

        chat.updated_at = func.now()

        db.commit()

        db.refresh(user_message)
        db.refresh(assistant_message)
        db.refresh(chat)

        return {
            "status": "success",
            "chat_id": chat.id,
            "question": {
                "id": user_message.id,
                "role": user_message.role,
                "content": user_message.content,
                "created_at": user_message.created_at
            },
            "answer": {
                "id": assistant_message.id,
                "role": assistant_message.role,
                "content": assistant_message.content,
                "created_at": assistant_message.created_at
            }
        }

    except Exception as error:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail=f"Failed to process chat message: {str(error)}"
        )


# ==========================================
# DELETE CHAT
# ==========================================

@router.delete("/{chat_id}")
def delete_chat(
    chat_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    chat = (
        db.query(ChatSession)
        .filter(
            ChatSession.id == chat_id,
            ChatSession.user_id == current_user.id
        )
        .first()
    )

    if chat is None:
        raise HTTPException(
            status_code=404,
            detail="Chat not found."
        )

    db.delete(chat)
    db.commit()

    return {
        "status": "success",
        "message": "Chat deleted successfully."
    }
