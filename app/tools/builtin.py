from sqlalchemy.orm import Session

from app.constraints.service import ConstraintService
from app.core.config import settings
from app.domains.health_conditions.repository import HealthConditionRepository
from app.domains.health_logs.repository import HealthLogRepository
from app.domains.profile.repository import UserRepository
from app.mcp.base import BaseMCPClient
from app.mcp.stub_client import StubMCPClient
from app.mcp.tavily import TAVILY_MCP_SERVER_NAME, build_tavily_mcp_client
from app.rag.service import RAGService
from app.tools.base import BaseTool, ToolResult
from app.tools.registry import ToolRegistry


def _build_default_mcp_client() -> BaseMCPClient:
    if settings.tavily_mcp_enabled and (settings.tavily_api_key or "").strip():
        return build_tavily_mcp_client()
    return StubMCPClient()


class UserProfileTool(BaseTool):
    name = "user_profile_reader"
    description = "Read user profile from business database."

    def __init__(self, db: Session) -> None:
        self.repo = UserRepository(db)

    def run(self, **kwargs) -> ToolResult:
        user = self.repo.get(kwargs["user_id"])
        return ToolResult(name=self.name, data=user)


class HealthConditionTool(BaseTool):
    name = "health_condition_reader"
    description = "Read self-reported health conditions."

    def __init__(self, db: Session) -> None:
        self.repo = HealthConditionRepository(db)

    def run(self, **kwargs) -> ToolResult:
        return ToolResult(name=self.name, data=self.repo.list_by_user(kwargs["user_id"]))


class HealthLogTool(BaseTool):
    name = "health_log_reader"
    description = "Read recent health logs."

    def __init__(self, db: Session) -> None:
        self.repo = HealthLogRepository(db)

    def run(self, **kwargs) -> ToolResult:
        return ToolResult(name=self.name, data=self.repo.list_by_user(kwargs["user_id"], limit=kwargs.get("limit", 7)))


class ConstraintTool(BaseTool):
    name = "rule_constraint_applier"
    description = "Apply deterministic health constraint rules."

    def run(self, **kwargs) -> ToolResult:
        return ToolResult(
            name=self.name,
            data=ConstraintService().apply_summary(kwargs.get("condition_names", [])),
        )


class RAGRetrievalTool(BaseTool):
    name = "rag_retriever"
    description = "Retrieve health knowledge from Chroma."

    def run(self, **kwargs) -> ToolResult:
        return ToolResult(name=self.name, data=RAGService().retrieve(kwargs["query"], kwargs.get("top_k", 3)))


class MCPTool(BaseTool):
    name = "mcp_connector"
    description = "Call external MCP tools through a client adapter."

    def __init__(self, client: BaseMCPClient | None = None) -> None:
        self.client = client or StubMCPClient()

    def run(self, **kwargs) -> ToolResult:
        return ToolResult(
            name=self.name,
            data=self.client.call_tool(kwargs["server_name"], kwargs["tool_name"], kwargs.get("arguments", {})),
        )


class MCPListToolsTool(BaseTool):
    name = "mcp_list_tools"
    description = "List tools exposed by an external MCP server."

    def __init__(self, client: BaseMCPClient | None = None) -> None:
        self.client = client or StubMCPClient()

    def run(self, **kwargs) -> ToolResult:
        return ToolResult(
            name=self.name,
            data=self.client.list_tools(kwargs["server_name"]),
        )


class TavilyMCPListToolsTool(BaseTool):
    name = "tavily_mcp_list_tools"
    description = "List tools exposed by the Tavily MCP server."

    def __init__(self, client: BaseMCPClient | None = None) -> None:
        self.client = client or _build_default_mcp_client()

    def run(self, **kwargs) -> ToolResult:
        return ToolResult(
            name=self.name,
            data=self.client.list_tools(kwargs.get("server_name", TAVILY_MCP_SERVER_NAME)),
        )


def build_tool_registry(db: Session) -> ToolRegistry:
    mcp_client = _build_default_mcp_client()
    registry = ToolRegistry()
    registry.register(UserProfileTool(db))
    registry.register(HealthConditionTool(db))
    registry.register(HealthLogTool(db))
    registry.register(ConstraintTool())
    registry.register(RAGRetrievalTool())
    registry.register(MCPListToolsTool(mcp_client))
    registry.register(MCPTool(mcp_client))
    registry.register(TavilyMCPListToolsTool(mcp_client))
    return registry
