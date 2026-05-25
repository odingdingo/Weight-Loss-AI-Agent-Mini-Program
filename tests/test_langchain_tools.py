import json

from app.rag.base import RetrievedDocument
from app.tools.langchain_tools import build_health_agent_langchain_tools, build_mcp_tools, build_rag_retriever_tool


class FakeRAGService:
    def __init__(self) -> None:
        self.calls = []

    def retrieve(self, query: str, top_k: int = 3) -> list[RetrievedDocument]:
        self.calls.append({"query": query, "top_k": top_k})
        return [
            RetrievedDocument(
                content="Low-impact aerobic exercise can reduce knee joint load.",
                metadata={"source": "local-guide"},
                score=0.91,
            )
        ]


class FakeMCPClient:
    def __init__(self) -> None:
        self.calls = []

    def list_tools(self, server_name: str) -> list[dict]:
        return [{"name": "search", "description": "Search tool"}]

    def call_tool(self, server_name: str, tool_name: str, arguments: dict) -> dict:
        self.calls.append({"server_name": server_name, "tool_name": tool_name, "arguments": arguments})
        return {"content": [{"type": "text", "text": "search result"}]}


def test_rag_retriever_langchain_tool_returns_serialized_documents() -> None:
    service = FakeRAGService()
    tool = build_rag_retriever_tool(service)

    result = json.loads(tool.invoke({"query": "knee exercise", "top_k": 2}))

    assert service.calls == [{"query": "knee exercise", "top_k": 2}]
    assert result["documents"][0]["content"].startswith("Low-impact")
    assert result["documents"][0]["metadata"] == {"source": "local-guide"}
    assert result["documents"][0]["score"] == 0.91


def test_mcp_langchain_tools_list_and_call_client_tools() -> None:
    client = FakeMCPClient()
    tools = {tool.name: tool for tool in build_mcp_tools(client)}

    listed = json.loads(tools["mcp_list_tools"].invoke({"server_name": "fake"}))
    called = json.loads(
        tools["mcp_call_tool"].invoke(
            {
                "server_name": "fake",
                "tool_name": "search",
                "arguments": {"query": "exercise safety"},
            }
        )
    )

    assert listed["tools"][0]["name"] == "search"
    assert client.calls == [
        {
            "server_name": "fake",
            "tool_name": "search",
            "arguments": {"query": "exercise safety"},
        }
    ]
    assert called["result"]["content"][0]["text"] == "search result"


def test_health_agent_langchain_tools_include_rag_and_mcp_tools() -> None:
    names = {tool.name for tool in build_health_agent_langchain_tools(mcp_client=FakeMCPClient())}

    assert {"rag_retriever", "mcp_list_tools", "mcp_call_tool"}.issubset(names)
