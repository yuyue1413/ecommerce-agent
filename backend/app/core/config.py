from functools import lru_cache
import os
from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_ROOT.parent


def resolve_env_file() -> Path:
    configured = os.getenv("APP_CONFIG_FILE") or os.getenv("ENV_FILE")
    if not configured:
        return BACKEND_ROOT / ".env"

    candidate = Path(configured)
    if candidate.is_absolute():
        return candidate

    cwd_candidate = Path.cwd() / candidate
    if cwd_candidate.exists():
        return cwd_candidate

    backend_candidate = BACKEND_ROOT / candidate
    if backend_candidate.exists():
        return backend_candidate

    return PROJECT_ROOT / candidate


class Settings(BaseSettings):
    app_name: str = "ecommerce-agent-api"
    app_env: str = "cloud"
    log_level: str = "INFO"
    api_prefix: str = "/api"

    postgres_host: str = ""
    postgres_port: int = 5432
    postgres_db: str = "ecommerce_agent"
    postgres_user: str = "ecommerce"
    postgres_password: str = ""
    postgres_min_pool_size: int = Field(default=1, ge=1)
    postgres_max_pool_size: int = Field(default=5, ge=1)
    postgres_connect_timeout_seconds: float = Field(default=1.0, ge=0.1, le=30)
    postgres_reconnect_backoff_seconds: float = Field(default=15.0, ge=0.0, le=300)

    jwt_secret_key: str = "change-me-in-local-env"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=43200, ge=1)
    dev_default_account: str = Field(
        default="android-dev", validation_alias=AliasChoices("DEV_DEFAULT_ACCOUNT", "DEV_DEFAULT_USERNAME")
    )
    dev_default_password: str = "android-dev"

    siliconflow_api_key: str = ""
    siliconflow_base_url: str = "https://api.siliconflow.cn/v1"
    embedding_provider: str = "ark"
    embedding_base_url: str = "https://ark.cn-beijing.volces.com/api/v3"
    embedding_api_key: str = ""
    embedding_model: str = "doubao-embedding-vision-251215"
    embedding_dimensions: int = Field(default=2048, ge=1)
    embedding_vector_type: str = "halfvec"
    embedding_input_type: str = "multimodal"
    embedding_batch_size: int = Field(default=16, ge=1, le=64)
    rag_top_k_default: int = Field(default=5, ge=1)
    rag_top_k_max: int = Field(default=20, ge=1, le=100)
    rag_rating_summary_timeout_seconds: float = Field(default=0.35, ge=0.05, le=10)

    llm_provider: str = "custom"
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""
    llm_temperature: float = Field(default=0.3, ge=0.0, le=2.0)
    llm_timeout_seconds: int = Field(default=60, ge=1)
    enable_image_understanding: bool = False
    vision_llm_base_url: str = ""
    vision_llm_api_key: str = ""
    vision_llm_model: str = ""
    vision_llm_timeout_seconds: int = Field(default=30, ge=1)
    enable_debug_trace_api: bool = False
    langgraph_checkpoint_enabled: bool = True
    langgraph_checkpoint_backend: str = "memory"
    agent_unified_planning_timeout_seconds: float = Field(default=8, ge=1, le=120)
    agent_hybrid_rule_direct_threshold: float = Field(default=0.86, ge=0.0, le=1.0)
    agent_hybrid_rule_assist_threshold: float = Field(default=0.65, ge=0.0, le=1.0)
    agent_hybrid_llm_timeout_seconds: float = Field(default=2.5, ge=0.1, le=30)
    agent_hybrid_llm_hard_timeout_seconds: float = Field(default=5.0, ge=0.1, le=60)
    rag_parallel_recall_enabled: bool = True
    rag_stage_timeout_seconds: float = Field(default=1.2, ge=0.1, le=30)
    agent_catalog_precheck_timeout_seconds: float = Field(default=0.8, ge=0.1, le=10)
    agent_memory_load_timeout_seconds: float = Field(default=0.8, ge=0.1, le=10)
    agent_context_tool_timeout_seconds: float = Field(default=0.8, ge=0.1, le=10)
    agent_feature_filter_timeout_seconds: float = Field(default=0.6, ge=0.05, le=10)
    agent_compose_first_delta_timeout_seconds: float = Field(default=1.5, ge=0.1, le=30)
    agent_exit_post_done_timeout_seconds: float = Field(default=1.5, ge=0.1, le=30)
    hot_query_cache_enabled: bool = True
    hot_query_cache_ttl_seconds: int = Field(default=300, ge=1, le=3600)
    hot_query_cache_max_size: int = Field(default=256, ge=1, le=10000)
    hot_query_cache_min_hits: int = Field(default=1, ge=1, le=100)
    rag_result_cache_enabled: bool = True
    rag_result_cache_ttl_seconds: int = Field(default=120, ge=1, le=3600)
    rag_result_cache_max_size: int = Field(default=256, ge=1, le=10000)
    db_public_cache_enabled: bool = True
    db_public_cache_ttl_seconds: int = Field(default=60, ge=1, le=3600)
    db_public_cache_max_size: int = Field(default=512, ge=1, le=10000)
    chat_attachment_storage_dir: str = "var/chat_attachments"
    chat_attachment_max_bytes: int = Field(default=5_000_000, ge=1024, le=20_000_000)
    chat_attachment_public_base_url: str = ""
    weather_timeout_seconds: int = Field(default=3, ge=1, le=30)
    tavily_api_key: str = ""
    tavily_base_url: str = "https://api.tavily.com"
    tavily_timeout_seconds: int = Field(default=5, ge=1, le=30)
    external_context_provider: str = "disabled"

    model_config = SettingsConfigDict(env_file=resolve_env_file(), env_file_encoding="utf-8-sig", extra="ignore")

    @property
    def database_url(self) -> str:
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
