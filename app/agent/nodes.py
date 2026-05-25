import json
from typing import Any, TypeAlias

from langchain_core.messages import HumanMessage
from sqlalchemy.orm import Session

from app.constraints.service import ConstraintService
from app.core.config import settings
from app.domains.health_conditions.repository import HealthConditionRepository
from app.domains.health_logs.repository import HealthLogRepository
from app.domains.profile.repository import UserRepository
from app.llm.factory import get_chat_model
from app.mcp.stdio_client import MCPClientError
from app.mcp.tavily import (
    TAVILY_MCP_SERVER_NAME,
    TAVILY_SEARCH_TOOL_NAMES,
    build_tavily_mcp_client,
    mcp_result_to_text,
)
from app.memory.db_store import DatabaseMemoryStore
from app.prompts.health_agent import (
    DIET_ADVICE_AGENT_SYSTEM_PROMPT,
    EXERCISE_MANAGEMENT_AGENT_SYSTEM_PROMPT,
    WEIGHT_LOSS_AGENT_SYSTEM_PROMPT,
)
from app.rag.service import RAGService
from app.safety.guardrails import with_health_disclaimer
from app.agent.state import HealthAgentState
from app.tools.langchain_tools import build_health_agent_langchain_tools

MessageContent: TypeAlias = str | list[dict[str, Any]]


def _to_public_dict(obj) -> dict:
    if obj is None:
        return {}
    return {key: value for key, value in vars(obj).items() if not key.startswith("_")}


def _to_prompt_json(value) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def _clean_image_urls(image_urls: list[str] | None) -> list[str]:
    return [url.strip() for url in image_urls or [] if url.strip()]


def _build_user_message_content(prompt: str, image_urls: list[str] | None) -> MessageContent:
    cleaned_urls = _clean_image_urls(image_urls)
    if not cleaned_urls:
        return prompt

    parts: list[dict[str, Any]] = []
    for url in cleaned_urls:
        parts.append({"type": "image_url", "image_url": {"url": url}})
    parts.append(
        {
            "type": "text",
            "text": f"{prompt}\n用户已提供图片，请结合图片内容回答。",
        }
    )
    return parts


def _build_langchain_response_agent(system_prompt: str):
    from langchain.agents import create_agent

    tools = [] if settings.llm_provider == "stub" else build_health_agent_langchain_tools()
    if tools:
        system_prompt = (
            f"{system_prompt}\n\n"
            "你可以根据问题自主决定是否调用工具：需要本地健康知识库时使用 rag_retriever；"
            "需要外部 MCP 能力时先用 mcp_list_tools 查看可用工具，再用 mcp_call_tool 调用；"
            "需要网页检索或最新外部信息时使用 tavily_mcp_search。工具结果只作为参考，"
            "最终回答必须遵守健康安全边界。"
        )
    return create_agent(model=get_chat_model(), tools=tools, system_prompt=system_prompt)


def _agent_result_to_text(result) -> str:
    if isinstance(result, str):
        return result
    if isinstance(result, dict):
        messages = result.get("messages") or []
        if messages:
            last_message = messages[-1]
            content = (
                last_message.get("content")
                if isinstance(last_message, dict)
                else getattr(last_message, "content", "")
            )
            return _content_to_text(content)
        if "output" in result:
            return _content_to_text(result["output"])
    return _content_to_text(getattr(result, "content", result))


def _content_to_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                parts.append(str(item.get("text", "")))
            elif isinstance(item, str):
                parts.append(item)
        return "\n".join(part for part in parts if part)
    return str(content or "")


def _build_context_prompt(state: HealthAgentState) -> str:
    memory = state.get("memory", {})
    short_term_memory = memory.get("short_term_buffer") or memory.get("short_term", [])
    return (
        f"用户提问：{state['message']}\n"
        f"用户画像：{_to_prompt_json(state.get('user_profile', {}))}\n"
        f"最近健康日志：{_to_prompt_json(state.get('recent_logs', []))}\n"
        f"已知健康状况：{_to_prompt_json(state.get('condition_names', []))}\n"
        f"健康约束：{_to_prompt_json(state.get('constraints', {}))}\n"
        f"短期记忆：{_to_prompt_json(short_term_memory)}\n"
        f"长期记忆：{_to_prompt_json(memory.get('long_term_summary'))}\n"
        f"用户偏好：{_to_prompt_json(memory.get('preferences', {}))}\n"
        f"网页检索参考：{_to_prompt_json(state.get('web_knowledge'))}\n"
        f"知识参考：{_to_prompt_json(state.get('knowledge', [])[:3])}"
    )


def _invoke_langchain_agent(
    system_prompt: str,
    prompt: str,
    image_urls: list[str] | None = None,
) -> str:
    agent = _build_langchain_response_agent(system_prompt)
    result = agent.invoke(
        {
            "messages": [
                HumanMessage(
                    content=_build_user_message_content(prompt, image_urls),
                )
            ]
        }
    )
    return _agent_result_to_text(result)


class HealthAgentNodes:
    def __init__(self, db: Session) -> None:
        self.db = db

    def load_user_context(self, state: HealthAgentState) -> HealthAgentState:
        user_id = state["user_id"]
        user = UserRepository(self.db).get(user_id)
        logs = HealthLogRepository(self.db).list_by_user(user_id, limit=7)
        conditions = HealthConditionRepository(self.db).list_by_user(user_id)
        return {
            **state,
            "user_profile": _to_public_dict(user),
            "recent_logs": [_to_public_dict(log) for log in logs],
            "condition_names": [condition.name for condition in conditions],
        }

    def load_memory(self, state: HealthAgentState) -> HealthAgentState:
        snapshot = DatabaseMemoryStore(self.db).load(state["user_id"], state.get("session_id"))
        return {
            **state,
            "memory": {
                "short_term": snapshot.short_term,
                "short_term_messages": snapshot.short_term_messages,
                "short_term_buffer": snapshot.short_term_buffer,
                "long_term_summary": snapshot.long_term_summary,
                "preferences": snapshot.preferences,
            },
        }

    def retrieve_health_knowledge(self, state: HealthAgentState) -> HealthAgentState:
        try:
            docs = RAGService().retrieve(state["message"], top_k=3)
            knowledge = [doc.content for doc in docs]
        except Exception:
            knowledge = []
        web_knowledge = self._retrieve_tavily_exercise_knowledge(state)
        if web_knowledge:
            knowledge.append(web_knowledge)
        return {**state, "knowledge": knowledge, "web_knowledge": web_knowledge}

    def apply_health_constraints(self, state: HealthAgentState) -> HealthAgentState:
        constraints = ConstraintService().apply_summary(state.get("condition_names", []))
        return {**state, "constraints": constraints}

    def decide_tools(self, state: HealthAgentState) -> HealthAgentState:
        selected = ["user_profile_reader", "health_condition_reader", "health_log_reader"]
        if state.get("knowledge"):
            selected.append("rag_retriever")
        return {**state, "selected_tools": selected}

    def exercise_management_agent(self, state: HealthAgentState) -> HealthAgentState:
        prompt = (
            f"{_build_context_prompt(state)}\n\n"
            "请只从运动管理角度输出子建议，重点关注运动类型、强度、频率、恢复和禁忌。"
        )
        exercise_advice = _invoke_langchain_agent(
            EXERCISE_MANAGEMENT_AGENT_SYSTEM_PROMPT,
            prompt,
        )
        agent_outputs = {**state.get("agent_outputs", {}), "exercise": exercise_advice}
        return {**state, "exercise_advice": exercise_advice, "agent_outputs": agent_outputs}

    def diet_advice_agent(self, state: HealthAgentState) -> HealthAgentState:
        prompt = (
            f"{_build_context_prompt(state)}\n\n"
            "请只从饮食建议角度输出子建议，重点关注饮食结构、热量控制、餐次安排和食物选择。"
        )
        diet_advice = _invoke_langchain_agent(
            DIET_ADVICE_AGENT_SYSTEM_PROMPT,
            prompt,
            state.get("image_urls"),
        )
        agent_outputs = {**state.get("agent_outputs", {}), "diet": diet_advice}
        return {**state, "diet_advice": diet_advice, "agent_outputs": agent_outputs}

    def build_response(self, state: HealthAgentState) -> HealthAgentState:
        prompt = (
            f"{_build_context_prompt(state)}\n\n"
            f"运动管理 Agent 子建议：{_to_prompt_json(state.get('exercise_advice'))}\n"
            f"饮食建议 Agent 子建议：{_to_prompt_json(state.get('diet_advice'))}\n\n"
            "请作为减肥管理总控 Agent，整合两个子建议，给出最终答复。"
        )
        answer = _invoke_langchain_agent(
            WEIGHT_LOSS_AGENT_SYSTEM_PROMPT,
            prompt,
        )
        return {**state, "answer": with_health_disclaimer(answer)}

    def _retrieve_tavily_exercise_knowledge(self, state: HealthAgentState) -> str | None:
        if not self._should_use_tavily_for_exercise(state):
            return None

        query = self._build_exercise_safety_query(state)
        arguments = {
            "query": query,
            "search_depth": settings.tavily_search_depth,
            "max_results": settings.tavily_search_max_results,
            "include_answer": True,
            "include_raw_content": False,
            "include_images": False,
        }
        client = build_tavily_mcp_client()
        for tool_name in TAVILY_SEARCH_TOOL_NAMES:
            try:
                result = client.call_tool(TAVILY_MCP_SERVER_NAME, tool_name, arguments)
                text = mcp_result_to_text(result)
                if text:
                    return f"Tavily 网页检索查询：{query}\n{text[:4000]}"
            except (MCPClientError, ValueError):
                continue
        return None

    def _should_use_tavily_for_exercise(self, state: HealthAgentState) -> bool:
        if not settings.tavily_mcp_enabled or not (settings.tavily_api_key or "").strip():
            return False

        text = f"{state.get('message', '')} {' '.join(state.get('condition_names', []))}".lower()
        exercise_keywords = [
            "运动",
            "锻炼",
            "训练",
            "跑步",
            "快走",
            "健身",
            "禁忌",
            "不能",
            "适合",
            "基础疾病",
            "exercise",
            "workout",
            "training",
        ]
        return any(keyword in text for keyword in exercise_keywords)

    def _build_exercise_safety_query(self, state: HealthAgentState) -> str:
        conditions = [name for name in state.get("condition_names", []) if name]
        condition_text = "、".join(conditions)
        if condition_text:
            return f"{condition_text} 基础疾病 运动禁忌 不适合哪些运动 权威健康指南"
        return f"{state.get('message', '')} 基础疾病 运动禁忌 不适合哪些运动 权威健康指南"
