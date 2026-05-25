import json
from typing import Any

from langchain_core.tools import BaseTool as LangChainBaseTool
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from app.core.config import settings
from app.mcp.base import BaseMCPClient
from app.mcp.stub_client import StubMCPClient
from app.mcp.tavily import (
    TAVILY_MCP_SERVER_NAME,
    TAVILY_SEARCH_TOOL_NAMES,
    build_tavily_mcp_client,
    mcp_result_to_text,
)
from app.rag.base import RetrievedDocument
from app.rag.service import RAGService


class RAGRetrievalInput(BaseModel):
    query: str = Field(..., description="User question or health topic to search in the local RAG knowledge base.")
    top_k: int = Field(default=3, ge=1, le=10, description="Maximum number of knowledge chunks to return.")


class MCPListToolsInput(BaseModel):
    server_name: str = Field(
        default=TAVILY_MCP_SERVER_NAME,
        description="MCP server name. Defaults to the configured Tavily MCP server.",
    )


class MCPCallToolInput(BaseModel):
    server_name: str = Field(
        default=TAVILY_MCP_SERVER_NAME,
        description="MCP server name. Defaults to the configured Tavily MCP server.",
    )
    tool_name: str = Field(..., description="Name of the MCP tool to call.")
    arguments: dict[str, Any] = Field(default_factory=dict, description="Arguments passed to the MCP tool.")


class TavilyMCPSearchInput(BaseModel):
    query: str = Field(..., description="Search query for current web information.")
    max_results: int = Field(default=5, ge=1, le=10, description="Maximum number of search results.")
    search_depth: str = Field(default="basic", description='Tavily search depth, usually "basic" or "advanced".')


def _build_default_mcp_client() -> BaseMCPClient:
    if settings.tavily_mcp_enabled and (settings.tavily_api_key or "").strip():
        return build_tavily_mcp_client()
    return StubMCPClient()


def _json_text(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def _document_to_dict(document: RetrievedDocument) -> dict[str, Any]:
    return {
        "content": document.content,
        "metadata": document.metadata,
        "score": document.score,
    }


def build_rag_retriever_tool(rag_service: RAGService | None = None) -> LangChainBaseTool:
    def retrieve_health_knowledge(query: str, top_k: int = 3) -> str:
        """Search the local health knowledge base before answering domain-specific health questions."""
        service = rag_service or RAGService()
        documents = service.retrieve(query=query, top_k=top_k)
        return _json_text({"documents": [_document_to_dict(document) for document in documents]})

    return StructuredTool.from_function(
        func=retrieve_health_knowledge,
        name="rag_retriever",
        description=(
            "Search the local RAG health knowledge base. Use this when the answer needs private "
            "or curated health knowledge that may not be present in the chat context."
        ),
        args_schema=RAGRetrievalInput,
    )


def build_mcp_tools(client: BaseMCPClient | None = None) -> list[LangChainBaseTool]:
    mcp_client = client or _build_default_mcp_client()

    def list_mcp_tools(server_name: str = TAVILY_MCP_SERVER_NAME) -> str:
        """List tools exposed by an MCP server."""
        return _json_text({"server_name": server_name, "tools": mcp_client.list_tools(server_name)})

    def call_mcp_tool(
        tool_name: str,
        arguments: dict[str, Any] | None = None,
        server_name: str = TAVILY_MCP_SERVER_NAME,
    ) -> str:
        """Call a tool exposed by an MCP server."""
        result = mcp_client.call_tool(server_name, tool_name, arguments or {})
        return _json_text({"server_name": server_name, "tool_name": tool_name, "result": result})

    tools: list[LangChainBaseTool] = [
        StructuredTool.from_function(
            func=list_mcp_tools,
            name="mcp_list_tools",
            description=(
                "List tools available from an MCP server. Use this first when you need to inspect "
                "an MCP server before deciding which MCP tool to call."
            ),
            args_schema=MCPListToolsInput,
        ),
        StructuredTool.from_function(
            func=call_mcp_tool,
            name="mcp_call_tool",
            description=(
                "Call a tool exposed by an MCP server. Use this for external data or capabilities "
                "provided through MCP."
            ),
            args_schema=MCPCallToolInput,
        ),
    ]

    if settings.tavily_mcp_enabled and (settings.tavily_api_key or "").strip():
        tools.append(_build_tavily_mcp_search_tool(mcp_client))

    return tools


def _build_tavily_mcp_search_tool(client: BaseMCPClient) -> LangChainBaseTool:
    def tavily_mcp_search(
        query: str,
        max_results: int = 5,
        search_depth: str = "basic",
    ) -> str:
        """Search the web through Tavily MCP for current or external information."""
        arguments = {
            "query": query,
            "search_depth": search_depth,
            "max_results": max_results,
            "include_answer": True,
            "include_raw_content": False,
            "include_images": False,
        }
        last_error: Exception | None = None
        for tool_name in TAVILY_SEARCH_TOOL_NAMES:
            try:
                result = client.call_tool(TAVILY_MCP_SERVER_NAME, tool_name, arguments)
                return mcp_result_to_text(result)
            except Exception as exc:
                last_error = exc
        if last_error is not None:
            raise last_error
        return ""

    return StructuredTool.from_function(
        func=tavily_mcp_search,
        name="tavily_mcp_search",
        description=(
            "Search the web through Tavily MCP. Use this when the user asks for current information "
            "or when health/exercise safety guidance may need fresh external references."
        ),
        args_schema=TavilyMCPSearchInput,
    )


def build_health_agent_langchain_tools(
    *,
    rag_service: RAGService | None = None,
    mcp_client: BaseMCPClient | None = None,
) -> list[LangChainBaseTool]:
    return [
        build_rag_retriever_tool(rag_service),
        *build_mcp_tools(mcp_client),
    ]
