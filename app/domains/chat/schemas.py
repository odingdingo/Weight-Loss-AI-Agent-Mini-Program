from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    user_id: int | None = None
    message: str
    session_id: str | None = None
    image_urls: list[str] = Field(default_factory=list)


class ChatResponse(BaseModel):
    user_id: int
    session_id: str | None
    answer: str
    applied_constraints: list[str]
    retrieved_knowledge: list[str]
