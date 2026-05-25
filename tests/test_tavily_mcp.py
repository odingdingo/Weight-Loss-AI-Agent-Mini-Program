from types import SimpleNamespace

from app.agent.nodes import HealthAgentNodes
from app.mcp.tavily import TAVILY_MCP_SERVER_NAME, build_tavily_mcp_client, mcp_result_to_text


def test_build_tavily_mcp_client_uses_env_key(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.mcp.tavily.settings",
        SimpleNamespace(
            tavily_api_key="tvly-test",
            tavily_mcp_package="tavily-mcp@latest",
            tavily_mcp_request_timeout_seconds=30,
            tavily_search_depth="basic",
            tavily_search_max_results=3,
        ),
    )

    client = build_tavily_mcp_client()
    config = client.servers[TAVILY_MCP_SERVER_NAME]

    assert config.command == ["npx", "-y", "tavily-mcp@latest"]
    assert config.env["TAVILY_API_KEY"] == "tvly-test"
    assert '"max_results": 3' in config.env["DEFAULT_PARAMETERS"]


def test_mcp_result_to_text_extracts_text_content() -> None:
    result = {"content": [{"type": "text", "text": "search summary"}]}

    assert mcp_result_to_text(result) == "search summary"


def test_builtin_tools_register_tavily_mcp_tool() -> None:
    from app.tools.builtin import TavilyMCPListToolsTool

    tool = TavilyMCPListToolsTool()

    assert tool.name == "tavily_mcp_list_tools"


def test_retrieve_health_knowledge_adds_tavily_results(monkeypatch) -> None:
    class FakeTavilyClient:
        def call_tool(self, server_name, tool_name, arguments):
            assert server_name == TAVILY_MCP_SERVER_NAME
            assert tool_name == "tavily_search"
            assert "髌骨软化" in arguments["query"]
            return {"content": [{"type": "text", "text": "避免突然高强度运动。"}]}

    monkeypatch.setattr("app.agent.nodes.RAGService.retrieve", lambda self, query, top_k=3: [])
    monkeypatch.setattr("app.agent.nodes.build_tavily_mcp_client", lambda: FakeTavilyClient())
    monkeypatch.setattr(
        "app.agent.nodes.settings",
        SimpleNamespace(
            tavily_mcp_enabled=True,
            tavily_api_key="tvly-test",
            tavily_search_depth="basic",
            tavily_search_max_results=3,
        ),
    )

    result = HealthAgentNodes(db=None).retrieve_health_knowledge(
        {
            "message": "我今天适合怎么运动？",
            "condition_names": ["髌骨软化"],
        }
    )

    assert "避免突然高强度运动" in result["web_knowledge"]
    assert result["web_knowledge"] in result["knowledge"]
