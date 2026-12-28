from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm_provider: str = "ollama"
    llm_model: str = "qwen2.5:7b"
    llm_api_key: str = "local"
    llm_base_url: str = "http://127.0.0.1:11434/v1"
    llm_context_tokens: int = 4096
    llm_timeout_seconds: int = 180
    llm_max_tokens: int = 900
    max_extraction_sources: int = 6
    max_extraction_excerpt_chars: int = 700

    api_host: str = "127.0.0.1"
    api_port: int = 8000

    data_dir: str = "data"
    knowledge_dir: str = "knowledge"

    research_timeout_seconds: int = 20
    research_delay_seconds: float = 0.6
    search_results_per_query: int = 5
    max_site_pages: int = 8
    max_internal_pages: int = 7
    max_external_pages: int = 8
    max_news_pages: int = 4
    max_gap_pages: int = 8
    max_page_chars: int = 12000
    cache_ttl_seconds: int = 86400
    max_job_searches: int = 80
    max_job_fetches: int = 80
    max_job_llm_calls: int = 4
    max_job_seconds: int = 600
    research_concurrency: int = 3
    knowledge_version: str = "2026-12-24"
    prompt_version: str = "2026-12-24"
    score_version: str = "2026-12-24"
    mcp_transport: str = "stdio"
    max_research_rounds: int = 2

    @property
    def data_path(self) -> Path:
        path = Path(self.data_dir)
        return path if path.is_absolute() else REPO_ROOT / path

    @property
    def knowledge_path(self) -> Path:
        path = Path(self.knowledge_dir)
        return path if path.is_absolute() else REPO_ROOT / path


settings = Settings()
