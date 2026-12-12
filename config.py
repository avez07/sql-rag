"""Central configuration, loaded from environment variables / .env."""
from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- SQL Server ---
    mssql_driver: str = "ODBC Driver 18 for SQL Server"
    mssql_server: str = "localhost,1433"
    mssql_database: str = "SalesDemo"
    mssql_user: str = "sa"
    mssql_password: str = ""
    mssql_trusted_connection: bool = False
    mssql_encrypt: bool = True
    mssql_trust_server_certificate: bool = True
    mssql_schemas: str = ""  # comma-separated; empty = all user schemas

    # --- Ollama ---
    ollama_host: str = "http://localhost:11434"
    llm_model: str = "qwen2.5-coder:14b"
    embed_model: str = "nomic-embed-text"
    llm_temperature: float = 0.0
    llm_num_ctx: int = 8192
    # nomic-embed-text expects task prefixes; set both to "" for other embedding models
    embed_doc_prefix: str = "search_document: "
    embed_query_prefix: str = "search_query: "

    # --- Qdrant ---
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str | None = None
    collection_prefix: str = "sqlrag"

    # --- Ingestion ---
    sample_rows: int = 3
    profile_categorical: bool = True
    categorical_max_values: int = 15
    categorical_max_len: int = 60

    # --- Retrieval / generation ---
    top_k_tables: int = 6
    top_k_examples: int = 3
    top_k_notes: int = 3
    max_context_tables: int = 10
    max_rows: int = 200
    max_retries: int = 3
    query_timeout_s: int = 30
    answer_preview_rows: int = 30

    @property
    def schema_filter(self) -> list[str]:
        return [s.strip() for s in self.mssql_schemas.split(",") if s.strip()]

    def connection_string(self, database: str | None = None) -> str:
        parts = [
            f"DRIVER={{{self.mssql_driver}}}",
            f"SERVER={self.mssql_server}",
            f"DATABASE={database or self.mssql_database}",
            f"Encrypt={'yes' if self.mssql_encrypt else 'no'}",
            f"TrustServerCertificate={'yes' if self.mssql_trust_server_certificate else 'no'}",
            "ApplicationIntent=ReadOnly",
        ]
        if self.mssql_trusted_connection:
            parts.append("Trusted_Connection=yes")
        else:
            parts.append(f"UID={self.mssql_user}")
            parts.append(f"PWD={{{self.mssql_password.replace('}', '}}')}}}")
        return ";".join(parts) + ";"

    def collection(self, kind: str) -> str:
        return f"{self.collection_prefix}_{kind}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
