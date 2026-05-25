from types import SimpleNamespace

from langchain_core.messages import HumanMessage

from app.llm.factory import get_chat_model
from app.llm.providers import init_zhipu_chat_model


class FakeChatModel:
    def __init__(self) -> None:
        self.messages = None
        self.bound_options = {}

    def bind(self, **kwargs):
        self.bound_options = kwargs
        return self

    def invoke(self, messages):
        self.messages = messages
        return SimpleNamespace(content="ok")


def test_llm_factory_builds_zhipu_chat_model(monkeypatch) -> None:
    captured = {}
    fake_model = FakeChatModel()

    def fake_init_chat_model(**kwargs):
        captured.update(kwargs)
        return fake_model

    monkeypatch.setattr("langchain.chat_models.init_chat_model", fake_init_chat_model)
    monkeypatch.setattr(
        "app.llm.factory.settings",
        SimpleNamespace(
            llm_provider="zhipu",
            zhipu_api_key="zhipu-test-key",
            llm_base_url="https://open.bigmodel.cn/api/paas/v4",
            llm_model="glm-5v-turbo",
            zhipu_thinking_type="enabled",
            zhipu_max_tokens=4096,
        ),
    )

    chat_model = get_chat_model()

    assert chat_model is fake_model
    assert captured["model_provider"] == "openai"
    assert captured["model"] == "glm-5v-turbo"
    assert captured["base_url"] == "https://open.bigmodel.cn/api/paas/v4"
    assert captured["api_key"] == "zhipu-test-key"
    assert captured["extra_body"] == {"thinking": {"type": "enabled"}}


def test_zhipu_chat_model_accepts_langchain_multimodal_messages(monkeypatch) -> None:
    fake_model = FakeChatModel()

    def fake_init_chat_model(**kwargs):
        return fake_model

    monkeypatch.setattr("langchain.chat_models.init_chat_model", fake_init_chat_model)

    chat_model = init_zhipu_chat_model(
        api_key="zhipu-test-key",
        base_url="https://open.bigmodel.cn/api/paas/v4",
        model="glm-5v-turbo",
        thinking_type="enabled",
        max_tokens=4096,
    )

    response = chat_model.bind(temperature=0.2, timeout=30).invoke(
        [
            HumanMessage(
                content=[
                    {
                        "type": "image_url",
                        "image_url": {"url": "https://example.com/meal.jpg"},
                    },
                    {"type": "text", "text": "请识别这张食物图片"},
                ],
            )
        ]
    )

    assert response.content == "ok"
    assert fake_model.messages == [
        HumanMessage(
            content=[
                {
                    "type": "image_url",
                    "image_url": {"url": "https://example.com/meal.jpg"},
                },
                {"type": "text", "text": "请识别这张食物图片"},
            ],
        )
    ]
    assert fake_model.bound_options == {"temperature": 0.2, "timeout": 30}


def test_zhipu_free_model_skips_thinking_extra_body(monkeypatch) -> None:
    captured = {}

    def fake_init_chat_model(**kwargs):
        captured.update(kwargs)
        return FakeChatModel()

    monkeypatch.setattr("langchain.chat_models.init_chat_model", fake_init_chat_model)

    init_zhipu_chat_model(
        api_key="zhipu-test-key",
        base_url="https://open.bigmodel.cn/api/paas/v4",
        model="glm-free",
        thinking_type="enabled",
        max_tokens=4096,
    )

    assert "extra_body" not in captured
