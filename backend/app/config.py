import logging
import os
from typing import List
from pydantic_settings import BaseSettings

_config_logger = logging.getLogger("edutrack.config")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_SUBFOLDER_PATH = os.path.join(os.path.dirname(BASE_DIR), "database", "edutrack.db")

if os.path.exists(os.path.dirname(DB_SUBFOLDER_PATH)):
    DEFAULT_DB_PATH = DB_SUBFOLDER_PATH.replace("\\", "/")
else:
    DEFAULT_DB_PATH = os.path.join(BASE_DIR, "edutrack.db").replace("\\", "/")

_DEV_DEFAULT_SECRET = "edutrack_alexandria_secret_key_2026_super_secure"


class Settings(BaseSettings):
    PROJECT_NAME: str = "ODAIHUB Educational Portal API"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")

    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{DEFAULT_DB_PATH}"
    )

    SECRET_KEY: str = os.getenv("SECRET_KEY", _DEV_DEFAULT_SECRET)
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

    CORS_ORIGINS: str = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000"
    )

    UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", "uploads")

    # Gemini (optional). Put the key in backend/.env or the server environment - never in code.
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    GEMINI_MAX_ROWS: int = 2000        # rows per uploaded file that may be converted with AI
    GEMINI_PARALLEL: int = 4           # Gemini requests in flight at once
    # Groq drafts the Team Daily Plan. Key and model come from backend/.env or the server environment.
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-120b"
    GROQ_TIMEOUT: int = 60             # seconds per request
    GROQ_MAX_TOKENS: int = 3500        # reply budget, counted against the per-minute token limit
    GROQ_TPM: int = 8000               # your account's tokens-per-minute limit for this model
    GROQ_REASONING_EFFORT: str = "low"  # low | medium | high (gpt-oss models only)
    # Rows that failed a CSV import are saved here as <uploaded name>bin.csv
    RECYCLE_BIN_DIR: str = os.getenv("RECYCLE_BIN_DIR", os.path.join(os.path.dirname(BASE_DIR), "database", "recycle_bin"))
    MAX_UPLOAD_SIZE_MB: int = 10
    # Team Daily Plan
    DAILY_PLAN_TIMEZONE: str = "Asia/Kolkata"
    DAILY_PLAN_WORK_START: int = 9          # local hour
    DAILY_PLAN_WORK_END: int = 18           # default task deadline
    DAILY_PLAN_QUIET_HOURS: float = 3       # working hours without an update on a started task
    DAILY_PLAN_RECAP_HOUR: int = 19
    DAILY_PLAN_WORKER: bool = True          # background job queue and reminders
    DAILY_PLAN_SYNC: str = "off"            # "inbox" hands approved tasks to dp_task_inbox
    # E-mail notices are sent only when SMTP_HOST and SMTP_FROM are set
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = ""
    SMTP_STARTTLS: bool = True

    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()

if settings.SECRET_KEY == _DEV_DEFAULT_SECRET:
    if settings.ENVIRONMENT.lower() == "production":
        raise RuntimeError("SECRET_KEY must be set to a strong random value in production.")
    _config_logger.warning("Using development fallback SECRET_KEY; set SECRET_KEY in environment for production.")
