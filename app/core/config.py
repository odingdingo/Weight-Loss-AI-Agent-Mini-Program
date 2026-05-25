from functools import lru_cache
import os

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Personal Health Agent"
    app_env: str = "local"
    debug: bool = True
    api_v1_prefix: str = "/api/v1"
    jwt_secret_key: str = Field(
        default_factory=lambda: os.getenv("JWT_SECRET_KEY", "local-dev-change-me")
    )
    jwt_expire_minutes: int = 60 * 24 * 30
    wechat_app_id: str | None = Field(default_factory=lambda: os.getenv("WECHAT_APP_ID"))
    wechat_app_secret: str | None = Field(default_factory=lambda: os.getenv("WECHAT_APP_SECRET"))

    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3306
    mysql_user: str = "root"
    mysql_password: str = "123456"
    mysql_database: str = "health_agent"

    chroma_persist_dir: str = ".chroma"
    chroma_collection: str = "health_knowledge"

    llm_provider: str = "zhipu"
    llm_model: str = "glm-5v-turbo"
    llm_base_url: str = "https://open.bigmodel.cn/api/paas/v4"
    llm_temperature: float = 0.7
    llm_timeout_seconds: float = 60
    llm_max_retries: int = 2
    aihubmix_api_key: str | None = Field(default_factory=lambda: os.getenv("AIHUBMIX_API_KEY"))
    zhipu_api_key: str | None = Field(default_factory=lambda: os.getenv("ZHIPU_API_KEY"))
    zhipu_thinking_type: str = "enabled"
    zhipu_max_tokens: int = 4096
    embedding_provider: str = "stub"
    embedding_model: str = "stub-embedding"
    openai_api_key: str | None = Field(default=None)
    
    tavily_api_key: str | None = Field(default_factory=lambda: os.getenv("TAVILY_API_KEY"))
    tavily_mcp_enabled: bool = True
    tavily_mcp_package: str = "tavily-mcp@latest"
    tavily_mcp_request_timeout_seconds: float = 60
    tavily_search_depth: str = "basic"
    tavily_search_max_results: int = 5

    aliyun_access_key_id: str | None = Field(
        default_factory=lambda: os.getenv("ALIYUN_ACCESS_KEY_ID")
    )
    aliyun_access_key_secret: str | None = Field(
        default_factory=lambda: os.getenv("ALIYUN_ACCESS_KEY_SECRET")
    )
    aliyun_oss_bucket: str = "health-agent"
    aliyun_oss_endpoint: str = "oss-cn-beijing.aliyuncs.com"
    aliyun_oss_diet_prefix: str = "miniapp"
    aliyun_oss_upload_policy_expires_seconds: int = 600
    aliyun_oss_upload_max_bytes: int = 10 * 1024 * 1024

    @property
    def database_url(self) -> str:
        return (
            f"mysql+pymysql://{self.mysql_user}:{self.mysql_password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}?charset=utf8mb4"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
