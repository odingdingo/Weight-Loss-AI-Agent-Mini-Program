import json

from app.core.config import settings
from app.mcp.stdio_client import MCPServerConfig, StdioMCPClient


TAVILY_MCP_SERVER_NAME = "tavily-mcp"
TAVILY_SEARCH_TOOL_NAMES = ("tavily_search", "tavily-search")


def build_tavily_mcp_client() -> StdioMCPClient:
    api_key = (settings.tavily_api_key or "").strip()
    if not api_key:
        raise ValueError("TAVILY_API_KEY is required to use Tavily MCP.")

    default_parameters = {
        "include_images": False,
        "include_raw_content": False,
        "search_depth": settings.tavily_search_depth,
        "max_results": settings.tavily_search_max_results,
    }
    return StdioMCPClient(
        {
            TAVILY_MCP_SERVER_NAME: MCPServerConfig(
                command=["npx", "-y", settings.tavily_mcp_package],
                env={
                    "TAVILY_API_KEY": api_key,
                    "DEFAULT_PARAMETERS": json.dumps(default_parameters, ensure_ascii=False),
                },
                request_timeout_seconds=settings.tavily_mcp_request_timeout_seconds,
            )
        }
    )


def mcp_result_to_text(result: dict) -> str:
    content = result.get("content")
    if not isinstance(content, list):
        return json.dumps(result, ensure_ascii=False, default=str)

    chunks: list[str] = []
    for item in content:
        if not isinstance(item, dict):
            chunks.append(str(item))
            continue
        text = item.get("text")
        if isinstance(text, str):
            chunks.append(text)
        else:
            chunks.append(json.dumps(item, ensure_ascii=False, default=str))
    return "\n".join(chunk for chunk in chunks if chunk).strip()
