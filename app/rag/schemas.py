from pydantic import BaseModel, Field


class DocumentImportRequest(BaseModel):
    content: str = Field(min_length=1)
    metadata: dict = Field(default_factory=dict)


class DocumentImportResponse(BaseModel):
    ids: list[str]


class RAGQueryResponse(BaseModel):
    content: str
    metadata: dict
    score: float | None = None

