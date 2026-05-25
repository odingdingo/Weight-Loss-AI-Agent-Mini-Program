from types import SimpleNamespace

from app.domains.profile.condition_extractor import MedicalConditionExtractor


def test_condition_extractor_fallback_splits_name_notes() -> None:
    extractor = MedicalConditionExtractor()

    result = extractor.fallback_extract("高血压：自报，需低盐和中低强度运动")

    assert result == [
        {
            "name": "高血压",
            "notes": "自报，需低盐和中低强度运动",
            "severity": None,
            "is_active": True,
        }
    ]


def test_condition_extractor_parses_llm_json(monkeypatch) -> None:
    class FakeChatModel:
        def bind(self, **kwargs):
            return self

        def invoke(self, messages):
            return SimpleNamespace(
                content=(
                    '{"conditions":[{"name":"高血压","notes":"自报，需低盐",'
                    '"severity":"mild","is_active":true}]}'
                )
            )

    monkeypatch.setattr(
        "app.domains.profile.condition_extractor.get_chat_model",
        lambda: FakeChatModel(),
    )

    conditions, source = MedicalConditionExtractor().extract("我有轻度高血压")

    assert source == "llm"
    assert conditions[0]["name"] == "高血压"
    assert conditions[0]["severity"] == "mild"
