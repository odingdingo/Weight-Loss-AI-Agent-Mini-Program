from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel, SimpleChatModel
from langchain_core.messages import BaseMessage

from app.llm.base import BaseEmbeddingClient


def _content_to_text(content: Any) -> str:
    if isinstance(content, str):
        return content

    text_parts = []
    image_count = 0
    if isinstance(content, list):
        for part in content:
            if isinstance(part, dict) and part.get("type") == "text":
                text_parts.append(str(part.get("text", "")))
            elif isinstance(part, dict) and part.get("type") == "image_url":
                image_count += 1
            elif isinstance(part, str):
                text_parts.append(part)
    if image_count:
        text_parts.append(f"[用户已上传 {image_count} 张图片]")
    return "\n".join(part for part in text_parts if part)


class StubChatModel(SimpleChatModel):
    @property
    def _llm_type(self) -> str:
        return "health-agent-stub"

    def _call(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any | None = None,
        **kwargs: Any,
    ) -> str:
        user_message = next(
            (
                _content_to_text(message.content)
                for message in reversed(messages)
                if message.type == "human"
            ),
            "",
        )
        return (
            "这是一个非诊断型健康管理建议草稿。"
            f"我会基于你的输入“{user_message}”结合健康约束、日志和知识库给出生活方式建议。"
        )


class StubEmbeddingClient(BaseEmbeddingClient):
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        # Deterministic placeholder for local development only.
        return [[float((sum(map(ord, text)) + i) % 997) / 997 for i in range(16)] for text in texts]


def init_openai_compatible_chat_model(
    *,
    api_key: str | None,
    base_url: str,
    model: str,
    api_key_name: str,
    temperature: float = 0.7,
    max_tokens: int | None = None,
    timeout: float = 60,
    max_retries: int = 2,
    extra_body: dict | None = None,
) -> BaseChatModel:
    if not api_key:
        raise ValueError(f"{api_key_name} is not configured.")

    from langchain.chat_models import init_chat_model

    kwargs = {
        "model": model,
        "model_provider": "openai",
        "api_key": api_key,
        "base_url": base_url.rstrip("/"),
        "temperature": temperature,
        "timeout": timeout,
        "max_retries": max_retries,
    }
    if max_tokens is not None:
        kwargs["max_tokens"] = max_tokens
    if extra_body:
        kwargs["extra_body"] = extra_body
    return init_chat_model(**kwargs)


def init_zhipu_chat_model(
    *,
    api_key: str | None,
    base_url: str,
    model: str,
    thinking_type: str = "disabled",
    max_tokens: int = 4096,
    temperature: float = 0.7,
    timeout: float = 60,
    max_retries: int = 2,
) -> BaseChatModel:
    return init_openai_compatible_chat_model(
        api_key=api_key,
        base_url=base_url,
        model=model,
        api_key_name="ZHIPU_API_KEY",
        temperature=temperature,
        max_tokens=max_tokens,
        timeout=timeout,
        max_retries=max_retries,
        extra_body=build_zhipu_extra_body(model, thinking_type),
    )


def build_zhipu_extra_body(model: str, thinking_type: str) -> dict | None:
    normalized_thinking = (thinking_type or "").strip().lower()
    if normalized_thinking in {"", "disabled", "none", "false"}:
        return None
    if "free" in model.lower():
        return None
    return {"thinking": {"type": thinking_type}}
