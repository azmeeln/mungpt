"""Runtime configuration for MunGPT, read from environment variables."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

# Local development keeps secrets in backend/.env (gitignored). In Docker and on
# Render there is no such file and the platform environment wins.
load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def _bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def _float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


BASE_DIR = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    app_name: str = "MunGPT"
    environment: str = os.getenv("MUNGPT_ENV", "development")
    version: str = "2.0.0"

    # --- external medical information providers -------------------------
    http_timeout_s: float = _float("MUNGPT_HTTP_TIMEOUT", 12.0)
    http_retries: int = _int("MUNGPT_HTTP_RETRIES", 2)
    cache_ttl_s: int = _int("MUNGPT_CACHE_TTL", 900)
    retrieval_limit: int = _int("MUNGPT_RETRIEVAL_LIMIT", 10)

    openfda_key: str = os.getenv("OPENFDA_API_KEY", "")
    ncbi_email: str = os.getenv("NCBI_EMAIL", "")
    ncbi_key: str = os.getenv("NCBI_API_KEY", "")

    # --- semantic chatbot -------------------------------------------------
    embedding_model: str = os.getenv(
        "MUNGPT_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
    )
    semantic_top_k: int = _int("MUNGPT_SEMANTIC_TOP_K", 5)
    semantic_threshold: float = _float("MUNGPT_SEMANTIC_THRESHOLD", 0.18)

    # --- configurable LLM (OpenAI-compatible) ----------------------------
    llm_provider: str = os.getenv("MUNGPT_LLM_PROVIDER", "deepseek")
    llm_api_key: str = os.getenv("MUNGPT_LLM_API_KEY", "")
    llm_base_url: str = os.getenv("MUNGPT_LLM_BASE_URL", "https://api.deepseek.com")
    llm_model: str = os.getenv("MUNGPT_LLM_MODEL", "deepseek-chat")
    llm_temperature: float = _float("MUNGPT_LLM_TEMPERATURE", 0.2)
    llm_max_tokens: int = _int("MUNGPT_LLM_MAX_TOKENS", 700)
    llm_timeout_s: float = _float("MUNGPT_LLM_TIMEOUT", 45.0)

    # --- safety -----------------------------------------------------------
    emergency_number: str = os.getenv("MUNGPT_EMERGENCY_NUMBER", "999")
    emergency_region: str = os.getenv("MUNGPT_EMERGENCY_REGION", "Malaysia")

    # --- data / privacy ---------------------------------------------------
    db_path: str = os.getenv("MUNGPT_DB_PATH", str(BASE_DIR / "data" / "mungpt.db"))
    persist_conversations: bool = _bool("MUNGPT_PERSIST_CONVERSATIONS", False)

    # Destructive evaluation reset. Off by default in production so a public
    # deployment cannot have its research data wiped by a visitor.
    allow_data_reset: bool = _bool(
        "MUNGPT_ALLOW_DATA_RESET",
        os.getenv("MUNGPT_ENV", "development").strip().lower() != "production",
    )

    cors_origins: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            origin.strip()
            for origin in os.getenv(
                "MUNGPT_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
            ).split(",")
            if origin.strip()
        )
    )

    @property
    def llm_configured(self) -> bool:
        return bool(self.llm_api_key)

    def public_config(self) -> dict:
        """Non-secret configuration safe to expose to the frontend."""
        return {
            "app_name": self.app_name,
            "version": self.version,
            "environment": self.environment,
            "embedding_model": self.embedding_model,
            "retrieval_limit": self.retrieval_limit,
            "semantic_top_k": self.semantic_top_k,
            "llm": {
                "configured": self.llm_configured,
                "provider": self.llm_provider if self.llm_configured else None,
                "model": self.llm_model if self.llm_configured else None,
            },
            "emergency": {
                "number": self.emergency_number,
                "region": self.emergency_region,
            },
            "privacy": {"persist_conversations": self.persist_conversations},
            "allow_data_reset": self.allow_data_reset,
        }


settings = Settings()
