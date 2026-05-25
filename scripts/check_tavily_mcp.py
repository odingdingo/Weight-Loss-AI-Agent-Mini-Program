import argparse

from app.mcp.tavily import (
    TAVILY_MCP_SERVER_NAME,
    TAVILY_SEARCH_TOOL_NAMES,
    build_tavily_mcp_client,
    mcp_result_to_text,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--search", action="store_true", help="Run a small Tavily search after listing tools.")
    args = parser.parse_args()

    client = build_tavily_mcp_client()
    tools = client.list_tools(TAVILY_MCP_SERVER_NAME)
    print(f"Tavily MCP list_tools returned {len(tools)} tools.")
    for tool in tools:
        name = tool.get("name", "<unnamed>")
        description = (tool.get("description") or "").replace("\n", " ")
        if len(description) > 100:
            description = description[:97] + "..."
        print(f"- {name}: {description}")

    if args.search:
        result = client.call_tool(
            TAVILY_MCP_SERVER_NAME,
            TAVILY_SEARCH_TOOL_NAMES[0],
            {
                "query": "高血压 运动禁忌 权威健康指南",
                "search_depth": "basic",
                "max_results": 1,
                "include_answer": True,
                "include_raw_content": False,
                "include_images": False,
            },
        )
        text = mcp_result_to_text(result)
        print("\nSample search result:")
        print(text[:1000])


if __name__ == "__main__":
    main()
