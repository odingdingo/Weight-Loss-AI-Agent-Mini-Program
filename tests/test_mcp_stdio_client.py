import sys

from app.mcp.stdio_client import MCPServerConfig, StdioMCPClient


FAKE_MCP_SERVER = r"""
import json
import sys

for line in sys.stdin:
    message = json.loads(line)
    method = message.get("method")
    request_id = message.get("id")
    if method == "initialize":
        result = {
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "fake-mcp", "version": "0.1.0"},
        }
    elif method == "tools/list":
        result = {
            "tools": [
                {
                    "name": "fake_tool",
                    "description": "Fake MCP tool",
                    "inputSchema": {"type": "object", "properties": {}},
                }
            ]
        }
    elif method == "tools/call":
        result = {"content": [{"type": "text", "text": "called"}]}
    else:
        continue
    print(json.dumps({"jsonrpc": "2.0", "id": request_id, "result": result}), flush=True)
"""


def test_stdio_mcp_client_lists_tools() -> None:
    client = StdioMCPClient({"fake": MCPServerConfig(command=[sys.executable, "-c", FAKE_MCP_SERVER])})

    tools = client.list_tools("fake")

    assert tools[0]["name"] == "fake_tool"


def test_stdio_mcp_client_calls_tool() -> None:
    client = StdioMCPClient({"fake": MCPServerConfig(command=[sys.executable, "-c", FAKE_MCP_SERVER])})

    result = client.call_tool("fake", "fake_tool", {})

    assert result["content"][0]["text"] == "called"
