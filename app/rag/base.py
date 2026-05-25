from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class RetrievedDocument:
    content: str
    metadata: dict = field(default_factory=dict)
    score: float | None = None


class BaseVectorStore(ABC):
    @abstractmethod
    def add_documents(self, documents: list[str], metadatas: list[dict] | None = None) -> list[str]:
        raise NotImplementedError

    @abstractmethod
    def query(self, query_text: str, top_k: int = 3) -> list[RetrievedDocument]:
        raise NotImplementedError

