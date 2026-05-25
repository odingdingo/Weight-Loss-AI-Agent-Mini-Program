from abc import ABC, abstractmethod


class BaseMCPClient(ABC):
    @abstractmethod
    def list_tools(self, server_name: str) -> list[dict]:
        raise NotImplementedError

    @abstractmethod
    def call_tool(self, server_name: str, tool_name: str, arguments: dict) -> dict:
        raise NotImplementedError
