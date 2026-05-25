from typing import Any, TypedDict


class HealthAgentState(TypedDict, total=False):
    user_id: int
    session_id: str | None
    message: str
    image_urls: list[str]
    user_profile: dict[str, Any] | None
    recent_logs: list[dict[str, Any]]
    condition_names: list[str]
    memory: dict[str, Any]
    knowledge: list[str]
    web_knowledge: str | None
    constraints: dict[str, Any]
    selected_tools: list[str]
    exercise_advice: str
    diet_advice: str
    agent_outputs: dict[str, str]
    answer: str
