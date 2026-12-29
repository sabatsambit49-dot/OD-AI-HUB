import os
import secrets
from pydantic_settings import BaseSettings

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_SUBFOLDER_PATH = os.path.join(os.path.dirname(BASE_DIR), "database", "edutrack.db")

if os.path.exists(os.path.dirname(DB_SUBFOLDER_PATH)):
    DEFAULT_DB_PATH = DB_SUBFOLDER_PATH.replace("\\", "/")
else:
    DEFAULT_DB_PATH = os.path.join(BASE_DIR, "edutrack.db").replace("\\", "/")

# Old values that are public in the repository and must never sign tokens.
_UNSAFE_KEYS = {"", "change-me", "edutrack_alexandria_secret_key_2026_super_secure"}
_KEY_FILE = os.path.join(BASE_DIR, ".secret_key")


def _local_secret_key() -> str:
    """Random signing key for installs that don't set SECRET_KEY; kept so restarts don't sign users out."""
    try:
        with open(_KEY_FILE, "x", encoding="utf-8") as fh:
            fh.write(secrets.token_urlsafe(48))
    except FileExistsError:
        pass
    with open(_KEY_FILE, encoding="utf-8") as fh:
        return fh.read().strip()


class Settings(BaseSettings):
    PROJECT_NAME: str = "ODAIHUB Educational Portal API"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{DEFAULT_DB_PATH}"
    )
    
    SECRET_KEY: str = ""
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours
    
    UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", "uploads")

    # Gemini (optional). Put the key in backend/.env or the server environment - never in code.
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    GEMINI_MAX_ROWS: int = 2000        # rows per uploaded file that may be converted with AI
    GEMINI_PARALLEL: int = 4           # Gemini requests in flight at once
    # Rows that failed a CSV import are saved here as <uploaded name>bin.csv
    RECYCLE_BIN_DIR: str = os.getenv("RECYCLE_BIN_DIR", os.path.join(os.path.dirname(BASE_DIR), "database", "recycle_bin"))
    MAX_UPLOAD_SIZE_MB: int = 10

    class Config:
        env_file = ".env"
        case_sensitive = True

settings = Settings()
if settings.SECRET_KEY in _UNSAFE_KEYS:
    settings.SECRET_KEY = _local_secret_key()
