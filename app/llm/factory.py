from langchain_core.language_models.chat_models import BaseChatModel

from app.core.config import settings
from app.llm.base import BaseEmbeddingClient
from app.llm.providers import (
    StubChatModel,
    StubEmbeddingClient,
    init_openai_compatible_chat_model,
    init_zhipu_chat_model,
)


def _setting(name: str, default):
    return getattr(settings, name, default)


def get_chat_model() -> BaseChatModel:
    if settings.llm_provider == "stub":
        return StubChatModel()

    if settings.llm_provider == "openai":
        return init_openai_compatible_chat_model(
            api_key=settings.openai_api_key,
            base_url=settings.llm_base_url,
            model=settings.llm_model,
            api_key_name="OPENAI_API_KEY",
            temperature=_setting("llm_temperature", 0.7),
            timeout=_setting("llm_timeout_seconds", 60),
            max_retries=_setting("llm_max_retries", 2),
        )

    if settings.llm_provider == "aihubmix":
        return init_openai_compatible_chat_model(
            api_key=settings.aihubmix_api_key,
            base_url=settings.llm_base_url,
            model=settings.llm_model,
            api_key_name="AIHUBMIX_API_KEY",
            temperature=_setting("llm_temperature", 0.7),
            timeout=_setting("llm_timeout_seconds", 60),
            max_retries=_setting("llm_max_retries", 2),
        )

    if settings.llm_provider == "zhipu":
        return init_zhipu_chat_model(
            api_key=settings.zhipu_api_key,
            base_url=settings.llm_base_url,
            model=settings.llm_model,
            thinking_type=settings.zhipu_thinking_type,
            max_tokens=settings.zhipu_max_tokens,
            temperature=_setting("llm_temperature", 0.7),
            timeout=_setting("llm_timeout_seconds", 60),
            max_retries=_setting("llm_max_retries", 2),
        )

    raise ValueError(f"Unsupported LLM provider: {settings.llm_provider}")


def get_embedding_client() -> BaseEmbeddingClient:
    if settings.embedding_provider == "stub":
        return StubEmbeddingClient()
    raise ValueError(f"Unsupported embedding provider: {settings.embedding_provider}")


if __name__ == "__main__":
    from langchain_core.messages import HumanMessage, SystemMessage

    chat_model = get_chat_model()
    response = chat_model.invoke(
        [
            SystemMessage(content="You are a helpful assistant."),
            HumanMessage(content="What is the capital of France?"),
        ]
    )
    print(response.content)
