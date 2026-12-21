from pathlib import Path
import os

from dotenv import load_dotenv


BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_ROOT.parent
load_dotenv(PROJECT_ROOT / ".env")

APP_NAME = "CreatorIQ API"
API_PREFIX = "/api"
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./creatoriq.db")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL.removeprefix("postgres://")
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL.removeprefix("postgresql://")
SECRET_KEY = os.getenv("SECRET_KEY", "")
if len(SECRET_KEY) < 32 or SECRET_KEY.startswith("replace-this-"):
    raise RuntimeError("Set SECRET_KEY to a private random value of at least 32 characters.")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if origin.strip()
]
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://127.0.0.1:5173").rstrip("/")
APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
RENDER_EXTERNAL_URL = os.getenv("RENDER_EXTERNAL_URL", "").rstrip("/")


def _oauth_redirect_uri(environment_name: str, path: str) -> str:
    configured = os.getenv(environment_name, "").strip()
    if configured:
        return configured
    if RENDER_EXTERNAL_URL:
        return f"{RENDER_EXTERNAL_URL}{path}"
    return f"http://localhost:8000{path}"


SMTP_HOST = os.getenv("SMTP_HOST", "").strip()
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USERNAME = os.getenv("SMTP_USERNAME", "").strip()
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM_EMAIL = os.getenv("SMTP_FROM_EMAIL", "").strip()
RESEND_API_KEY = os.getenv("RESEND_API_KEY", "").strip()
RESEND_FROM_EMAIL = os.getenv("RESEND_FROM_EMAIL", "").strip()
YOUTUBE_CLIENT_ID = os.getenv("YOUTUBE_CLIENT_ID", "").strip()
YOUTUBE_CLIENT_SECRET = os.getenv("YOUTUBE_CLIENT_SECRET", "").strip()
YOUTUBE_REDIRECT_URI = _oauth_redirect_uri(
    "YOUTUBE_REDIRECT_URI", "/api/integrations/youtube/callback"
)
YOUTUBE_CONFIGURED = bool(YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET)

META_APP_ID = os.getenv("META_APP_ID", "").strip()
META_APP_SECRET = os.getenv("META_APP_SECRET", "").strip()
META_REDIRECT_URI = _oauth_redirect_uri(
    "META_REDIRECT_URI", "/api/integrations/meta/callback"
)
META_CONFIGURED = bool(META_APP_ID and META_APP_SECRET)

LINKEDIN_CLIENT_ID = os.getenv("LINKEDIN_CLIENT_ID", "").strip()
LINKEDIN_CLIENT_SECRET = os.getenv("LINKEDIN_CLIENT_SECRET", "").strip()
LINKEDIN_REDIRECT_URI = _oauth_redirect_uri(
    "LINKEDIN_REDIRECT_URI", "/api/integrations/linkedin/callback"
)
LINKEDIN_API_VERSION = os.getenv("LINKEDIN_API_VERSION", "202610").strip()
LINKEDIN_READ_POSTS = os.getenv("LINKEDIN_READ_POSTS", "false").strip().lower() in {"true", "1", "yes"}
LINKEDIN_READ_POST_ANALYTICS = os.getenv("LINKEDIN_READ_POST_ANALYTICS", "false").strip().lower() in {"true", "1", "yes"}
LINKEDIN_CONFIGURED = bool(LINKEDIN_CLIENT_ID and LINKEDIN_CLIENT_SECRET)

META_GRAPH_VERSION = os.getenv("META_GRAPH_VERSION", "v27.0").strip()
