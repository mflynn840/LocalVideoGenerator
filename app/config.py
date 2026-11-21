import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    secret_key: str = os.getenv("APP_SECRET_KEY", "unsafe-development-key")
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./data/library.db")
    media_dir: Path = Path(os.getenv("MEDIA_DIR", "./data/media"))
    model_cache_dir: Path = Path(os.getenv("MODEL_CACHE_DIR", "./models"))
    default_model: str = os.getenv("DEFAULT_MODEL", "wan-t2v-1.3b")
    max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "50"))
    max_video_seconds: int = int(os.getenv("MAX_VIDEO_SECONDS", "30"))
    hf_token: str | None = os.getenv("HF_TOKEN") or None
    ollama_url: str = os.getenv("OLLAMA_URL", "http://ollama:11434").rstrip("/")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "llama3.2:3b")


settings = Settings()
