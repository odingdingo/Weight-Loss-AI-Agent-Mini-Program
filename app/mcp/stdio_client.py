import json
import os
import queue
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass, field
from typing import Any

from app.mcp.base import BaseMCPClient


class MCPClientError(RuntimeError):
    pass


@dataclass(frozen=True)
class MCPServerConfig:
    command: list[str]
    env: dict[str, str] = field(default_factory=dict)
    cwd: str | None = None
    request_timeout_seconds: float = 60


class StdioMCPClient(BaseMCPClient):
    def __init__(self, servers: dict[str, MCPServerConfig]) -> None:
        self.servers = servers

    def list_tools(self, server_name: str) -> list[dict]:
        tools: list[dict] = []
        cursor: str | None = None
        with _StdioMCPSession(self._server_config(server_name)) as session:
            while True:
                params = {"cursor": cursor} if cursor else {}
                result = session.request("tools/list", params)
                tools.extend(result.get("tools", []))
                cursor = result.get("nextCursor")
                if not cursor:
                    return tools

    def call_tool(self, server_name: str, tool_name: str, arguments: dict) -> dict:
        with _StdioMCPSession(self._server_config(server_name)) as session:
            return session.request("tools/call", {"name": tool_name, "arguments": arguments})

    def _server_config(self, server_name: str) -> MCPServerConfig:
        try:
            return self.servers[server_name]
        except KeyError as exc:
            raise ValueError(f"Unknown MCP server: {server_name}") from exc


class _StdioMCPSession:
    def __init__(self, config: MCPServerConfig) -> None:
        self.config = config
        self._next_id = 1
        self._messages: queue.Queue[dict[str, Any]] = queue.Queue()
        self._stderr_lines: list[str] = []
        self._invalid_stdout_lines: list[str] = []
        self._process: subprocess.Popen[str] | None = None

    def __enter__(self) -> "_StdioMCPSession":
        env = {**os.environ, **self.config.env}
        self._process = subprocess.Popen(
            self._resolved_command(),
            cwd=self.config.cwd,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        threading.Thread(target=self._read_stdout, daemon=True).start()
        threading.Thread(target=self._read_stderr, daemon=True).start()
        self.request(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "personal-health-agent", "version": "0.1.0"},
            },
        )
        self.notify("notifications/initialized", {})
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        process = self._process
        if process is None:
            return
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()

    def request(self, method: str, params: dict | None = None) -> dict:
        request_id = self._next_id
        self._next_id += 1
        self._write({"jsonrpc": "2.0", "id": request_id, "method": method, "params": params or {}})
        return self._wait_for_response(request_id)

    def notify(self, method: str, params: dict | None = None) -> None:
        self._write({"jsonrpc": "2.0", "method": method, "params": params or {}})

    def _write(self, message: dict) -> None:
        process = self._require_process()
        if process.stdin is None:
            raise MCPClientError("MCP server stdin is not available.")
        process.stdin.write(json.dumps(message, ensure_ascii=False, separators=(",", ":")) + "\n")
        process.stdin.flush()

    def _wait_for_response(self, request_id: int) -> dict:
        deadline = time.monotonic() + self.config.request_timeout_seconds
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise MCPClientError(self._format_error(f"Timed out waiting for response id={request_id}."))

            process = self._require_process()
            if process.poll() is not None and self._messages.empty():
                raise MCPClientError(self._format_error(f"MCP server exited with code {process.returncode}."))

            try:
                message = self._messages.get(timeout=min(0.25, remaining))
            except queue.Empty:
                continue

            if message.get("id") != request_id:
                continue
            if "error" in message:
                raise MCPClientError(self._format_error(f"MCP error response: {message['error']}"))
            result = message.get("result", {})
            if not isinstance(result, dict):
                raise MCPClientError(self._format_error(f"Unexpected MCP result: {result!r}"))
            return result

    def _read_stdout(self) -> None:
        process = self._require_process()
        if process.stdout is None:
            return
        for line in process.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                message = json.loads(line)
            except json.JSONDecodeError:
                self._invalid_stdout_lines.append(line)
                continue
            if isinstance(message, dict):
                self._messages.put(message)

    def _read_stderr(self) -> None:
        process = self._require_process()
        if process.stderr is None:
            return
        for line in process.stderr:
            line = line.strip()
            if line:
                self._stderr_lines.append(line)

    def _require_process(self) -> subprocess.Popen[str]:
        if self._process is None:
            raise MCPClientError("MCP server process has not been started.")
        return self._process

    def _resolved_command(self) -> list[str]:
        command = self.config.command
        executable = shutil.which(command[0])
        if executable is None:
            raise MCPClientError(f"MCP server executable not found: {command[0]}")
        return [executable, *command[1:]]

    def _format_error(self, message: str) -> str:
        details = [message]
        if self._stderr_lines:
            details.append("stderr:\n" + "\n".join(self._stderr_lines[-20:]))
        if self._invalid_stdout_lines:
            details.append("invalid stdout:\n" + "\n".join(self._invalid_stdout_lines[-20:]))
        return "\n".join(details)
