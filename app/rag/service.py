from app.rag.base import BaseVectorStore, RetrievedDocument
from app.rag.chroma_store import ChromaVectorStore
from app.rag.text_splitter import split_text


class RAGService:
    def __init__(self, store: BaseVectorStore | None = None) -> None:
        self.store = store or ChromaVectorStore()

    def import_document(self, content: str, metadata: dict | None = None) -> list[str]:
        chunks = split_text(content)
        metadatas = [{**(metadata or {}), "chunk_index": index} for index, _ in enumerate(chunks)]
        return self.store.add_documents(chunks, metadatas)

    def retrieve(self, query: str, top_k: int = 3) -> list[RetrievedDocument]:
        return self.store.query(query, top_k)

