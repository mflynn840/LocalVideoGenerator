import logging
import warnings
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.api import router
from app.config import settings
from app.database import initialize_database

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)
APP_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = APP_DIR / "static" / "dist"
FRONTEND_ENTRY = FRONTEND_DIR / "index.html"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if settings.secret_key == "unsafe-development-key":
        warnings.warn("APP_SECRET_KEY is not set. Do not expose this development configuration.", stacklevel=1)
    initialize_database()
    yield


app = FastAPI(title="Local Video Generator", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.secret_key,
    session_cookie="lvg_session",
    same_site="lax",
    https_only=False,
    max_age=60 * 60 * 24 * 14,
)
if FRONTEND_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")
app.include_router(router)


@app.get("/", response_class=HTMLResponse)
def home():
    if not FRONTEND_ENTRY.is_file():
        return HTMLResponse(
            "<main><h1>Frontend is not built</h1><p>Run <code>cd frontend && npm ci && npm run build</code>.</p></main>",
            status_code=503,
        )
    return FileResponse(FRONTEND_ENTRY, media_type="text/html")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
