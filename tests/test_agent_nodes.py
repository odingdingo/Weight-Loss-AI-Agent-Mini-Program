from app.agent.nodes import HealthAgentNodes
from app.safety.guardrails import SAFETY_DISCLAIMER


class CapturingAgent:
    def __init__(self, answer: str = "建议今天选择低冲击有氧。") -> None:
        self.answer = answer
        self.payload = None

    def invoke(self, payload):
        self.payload = payload
        return {"messages": [{"role": "assistant", "content": self.answer}]}


def test_exercise_agent_includes_user_context_in_langchain_agent_prompt(monkeypatch) -> None:
    agent = CapturingAgent()
    captured = {}

    def fake_build_agent(system_prompt: str):
        captured["system_prompt"] = system_prompt
        return agent

    monkeypatch.setattr("app.agent.nodes._build_langchain_response_agent", fake_build_agent)

    result = HealthAgentNodes(db=None).exercise_management_agent(
        {
            "user_id": 1,
            "session_id": "test-session",
            "message": "我今天适合怎么运动？",
            "user_profile": {
                "name": "Demo User",
                "goals": "提升心肺能力，稳定睡眠",
            },
            "recent_logs": [
                {
                    "sleep_hours": 6.5,
                    "notes": "久坐较多，晚饭偏咸",
                }
            ],
            "condition_names": ["高血压", "膝关节不适"],
            "constraints": {"matched_conditions": ["高血压"]},
            "memory": {
                "short_term": ["user: 我喜欢快走"],
                "long_term_summary": "用户喜欢快走。",
                "preferences": {"exercise": ["快走"]},
            },
            "knowledge": ["低冲击运动适合膝关节不适人群。"],
        }
    )

    user_prompt = agent.payload["messages"][0].content
    assert "Demo User" in user_prompt
    assert "提升心肺能力" in user_prompt
    assert "久坐较多" in user_prompt
    assert "高血压" in user_prompt
    assert "低冲击运动" in user_prompt
    assert "运动管理 Agent" in captured["system_prompt"]
    assert result["exercise_advice"] == "建议今天选择低冲击有氧。"
    assert result["agent_outputs"]["exercise"] == "建议今天选择低冲击有氧。"


def test_diet_agent_sends_image_urls_as_multimodal_content(monkeypatch) -> None:
    agent = CapturingAgent()
    monkeypatch.setattr("app.agent.nodes._build_langchain_response_agent", lambda _: agent)

    HealthAgentNodes(db=None).diet_advice_agent(
        {
            "user_id": 1,
            "session_id": "test-session",
            "message": "请识别这顿饭并给出饮食建议",
            "image_urls": [" https://example.com/meal.jpg "],
            "user_profile": {},
            "recent_logs": [],
            "condition_names": [],
            "constraints": {},
            "memory": {},
            "knowledge": [],
        }
    )

    user_content = agent.payload["messages"][0].content
    assert user_content[0] == {
        "type": "image_url",
        "image_url": {"url": "https://example.com/meal.jpg"},
    }
    assert user_content[1]["type"] == "text"
    assert "请识别这顿饭" in user_content[1]["text"]


def test_weight_loss_agent_combines_sub_agent_outputs(monkeypatch) -> None:
    agent = CapturingAgent("今天快走 20 分钟，晚餐减少油炸食物。")
    captured = {}

    def fake_build_agent(system_prompt: str):
        captured["system_prompt"] = system_prompt
        return agent

    monkeypatch.setattr("app.agent.nodes._build_langchain_response_agent", fake_build_agent)

    result = HealthAgentNodes(db=None).build_response(
        {
            "user_id": 1,
            "session_id": "test-session",
            "message": "我想减肥，今天怎么安排？",
            "user_profile": {},
            "recent_logs": [],
            "condition_names": [],
            "constraints": {},
            "memory": {},
            "knowledge": [],
            "exercise_advice": "运动子建议：快走 20 分钟。",
            "diet_advice": "饮食子建议：减少油炸，增加蛋白质。",
        }
    )

    user_prompt = agent.payload["messages"][0].content
    assert "运动子建议：快走 20 分钟" in user_prompt
    assert "饮食子建议：减少油炸" in user_prompt
    assert "减肥管理总控 Agent" in captured["system_prompt"]
    assert result["answer"].startswith(SAFETY_DISCLAIMER)
