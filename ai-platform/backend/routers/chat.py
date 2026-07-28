"""
RAG Chatbot Router — RAG + FAISS + LangChain
POST /chat
POST /upload-dataset (index into FAISS)
"""

from fastapi import APIRouter, UploadFile, File, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import os
import tempfile
import logging

from services.rag_service import RAGService

logger = logging.getLogger(__name__)
from config import settings
router = APIRouter()

rag_service = RAGService()


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str
    history: Optional[List[Dict[str, Any]]] = []


class ChatResponse(BaseModel):
    response: str
    sources: Optional[List[str]] = []
    tokens_used: Optional[int] = None


@router.post("/upload-dataset", summary="Upload and index dataset into FAISS vector store")
async def upload_dataset(file: UploadFile = File(...)):
    """
    Upload a dataset file and index it into FAISS for RAG queries.
    Supports: CSV, Excel, JSON, TXT, PDF
    """
    allowed = {".csv", ".xlsx", ".json", ".txt", ".pdf"}
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in allowed:
        raise HTTPException(400, f"Unsupported file type: {ext}. Allowed: {allowed}")

    try:
        content = await file.read()
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
            tmp.write(content)
            tmp_path = tmp.name

        result = await rag_service.index_document(tmp_path, file.filename, ext)
        os.unlink(tmp_path)
        return result
    except Exception as e:
        logger.error(f"Upload failed: {e}")
        raise HTTPException(500, str(e))


@router.post("/chat", response_model=ChatResponse, summary=f"RAG-powered chat with {settings.OPENAI_MODEL}")
async def chat(request: ChatRequest):
    """
    Ask questions about indexed datasets using the configured model + FAISS RAG.
    Answers are grounded ONLY in the uploaded data — no hallucination.
    """
    try:
        response = await rag_service.query(request.message, request.history)
        return response
    except Exception as e:
        logger.error(f"Chat error: {e}")
        raise HTTPException(500, str(e))
