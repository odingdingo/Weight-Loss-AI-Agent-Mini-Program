from uuid import uuid4

import chromadb

from app.core.config import settings
from app.rag.base import BaseVectorStore, RetrievedDocument


class StubChromaEmbeddingFunction:
    """Local deterministic embedding for scaffold use.

    Replace this with a production embedding provider before relying on recall quality.
    """

    def __call__(self, input: list[str]) -> list[list[float]]:  # Chroma expects this signature.
        return [
            [float((sum(map(ord, text)) + index) % 997) / 997 for index in range(32)]
            for text in input
        ]

    def embed_documents(self, input: list[str]) -> list[list[float]]:
        return self(input)

    def embed_query(self, input: list[str]) -> list[list[float]]:
        return self(input)

    def name(self) -> str:
        return "stub-local-deterministic"


class ChromaVectorStore(BaseVectorStore):
    def __init__(self, collection_name: str | None = None) -> None:
        self.client = chromadb.PersistentClient(path=settings.chroma_persist_dir)
        self.collection = self.client.get_or_create_collection(
            name=collection_name or settings.chroma_collection,
            embedding_function=StubChromaEmbeddingFunction(),
        )

    def add_documents(self, documents: list[str], metadatas: list[dict] | None = None) -> list[str]:
        ids = [str(uuid4()) for _ in documents]
        self.collection.add(
            ids=ids,
            documents=documents,
            metadatas=metadatas or [{} for _ in documents],
        )
        return ids

    def query(self, query_text: str, top_k: int = 3) -> list[RetrievedDocument]:
        result = self.collection.query(query_texts=[query_text], n_results=top_k)
        docs = result.get("documents", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0] if result.get("distances") else []
        return [
            RetrievedDocument(
                content=doc,
                metadata=metadatas[index] or {},
                score=distances[index] if index < len(distances) else None,
            )
            for index, doc in enumerate(docs)
        ]
