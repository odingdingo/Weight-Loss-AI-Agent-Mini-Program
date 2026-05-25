from app.mcp.base import BaseMCPClient

# 本地测试用的 MCP 客户端，返回固定的工具列表和调用结果
class StubMCPClient(BaseMCPClient):
    def list_tools(self, server_name: str) -> list[dict]:
        return [
            {
                "name": "stub_tool",
                "description": f"Stub tool for MCP server {server_name}.",
                "inputSchema": {"type": "object", "properties": {}},
            }
        ]

    def call_tool(self, server_name: str, tool_name: str, arguments: dict) -> dict:
        return {
            "server": server_name,
            "tool": tool_name,
            "arguments": arguments,
            "status": "stubbed",
            "data": None,
        }
