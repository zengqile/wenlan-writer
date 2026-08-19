from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    """Load a tiny .env file without adding a runtime dependency."""
    for candidate in (BASE_DIR.parent / ".env", BASE_DIR / ".env"):
        if not candidate.exists():
            continue
        for raw_line in candidate.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value


_load_dotenv()


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(slots=True)
class Settings:
    app_name: str = "文澜 WenLan"
    data_dir: Path = field(
        default_factory=lambda: Path(os.getenv("WENLAN_DATA_DIR", str(BASE_DIR / "data")))
    )
    database_path: Path | None = None
    llm_api_key: str = field(default_factory=lambda: os.getenv("LLM_API_KEY", ""))
    llm_base_url: str = field(
        default_factory=lambda: os.getenv("LLM_BASE_URL", "https://api.deepseek.com")
    )
    llm_model: str = field(default_factory=lambda: os.getenv("LLM_MODEL", "deepseek-chat"))
    llm_temperature: float = field(
        default_factory=lambda: float(os.getenv("LLM_TEMPERATURE", "0.35"))
    )
    llm_timeout: float = field(default_factory=lambda: float(os.getenv("LLM_TIMEOUT", "90")))
    offline_mode: bool = field(default_factory=lambda: _env_bool("OFFLINE_MODE", False))
    cors_origins: list[str] = field(
        default_factory=lambda: [
            origin.strip()
            for origin in os.getenv(
                "WENLAN_CORS_ORIGINS",
                "http://localhost:5173,http://127.0.0.1:5173",
            ).split(",")
            if origin.strip()
        ]
    )

    def __post_init__(self) -> None:
        self.data_dir = self.data_dir if self.data_dir.is_absolute() else BASE_DIR / self.data_dir
        if self.database_path is None:
            self.database_path = self.data_dir / "wenlan.db"

    @property
    def engine_mode(self) -> str:
        if self.llm_api_key and not self.offline_mode:
            return "model"
        return "offline"


settings = Settings()
