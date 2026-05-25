from fastapi import APIRouter

from app.rag.schemas import DocumentImportRequest, DocumentImportResponse, RAGQueryResponse
from app.rag.service import RAGService

router = APIRouter(prefix="/rag", tags=["rag"])


@router.post("/documents", response_model=DocumentImportResponse)
def import_document(payload: DocumentImportRequest):
    return DocumentImportResponse(ids=RAGService().import_document(payload.content, payload.metadata))


@router.get("/query", response_model=list[RAGQueryResponse])
def query_knowledge(q: str, top_k: int = 3):
    return [RAGQueryResponse(**doc.__dict__) for doc in RAGService().retrieve(q, top_k)]

