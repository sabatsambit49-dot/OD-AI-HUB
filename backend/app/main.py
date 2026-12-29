import os
import asyncio
import logging
from datetime import datetime
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.database.base import Base
from app.database.session import engine
from app.database.migrate import ensure_schema
from app.services import catalog_service
from app.services.daily_plan import worker as daily_plan_worker
from app.models.daily_plan import install_guards
from app.routers import (
    states,
    districts,
    institution_types,
    institutions,
    courses,
    programs,
    branches,
    academic_years,
    syllabus,
    events,
    information,
    auth,
    graph_data,
    bulk,
    links,
    course_matrix,
    coaching,
    problem_statements,
    admin_users,
    admin_academy,
    admin_website,
    public_academy,
    public_website,
    catalog,
    daily_plan
)
import app.models

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("edutrack.keepalive")

# Initialize database tables, then add any columns an older server database is missing
Base.metadata.create_all(bind=engine)
ensure_schema(engine, Base.metadata)
install_guards(engine)

# Guarantee the single built-in administrator account exists
from app.database.session import SessionLocal
from app.bootstrap import ensure_admin_user
_boot_db = SessionLocal()
try:
    ensure_admin_user(_boot_db)
    catalog_service.sync_catalog(_boot_db)
finally:
    _boot_db.close()

# Ensure upload directory exists
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url=f"{settings.API_V1_STR}/docs",
    redoc_url=f"{settings.API_V1_STR}/redoc",
)

# Strip trailing slashes on API paths (e.g. /api/v1/coaching/ -> /api/v1/coaching).
# Otherwise FastAPI answers with a 307 redirect whose Location uses the *internal* host/scheme
# behind a reverse proxy, which the browser blocks -> "Failed to fetch" (works on localhost only).
class _TrailingSlashMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            path = scope.get("path", "")
            if path.startswith(settings.API_V1_STR + "/") and len(path) > len(settings.API_V1_STR) + 1 and path.endswith("/"):
                scope = dict(scope)
                scope["path"] = path.rstrip("/")
                raw = scope.get("raw_path")
                if raw:
                    scope["raw_path"] = raw.rstrip(b"/")
        await self.app(scope, receive, send)

app.add_middleware(_TrailingSlashMiddleware)

# CORS middleware configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Cache-Control middleware: prevents browser/AWS CDN from mixing up or serving stale replaced images
@app.middleware("http")
async def add_cache_control_headers(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path
    if path.startswith("/static/uploads"):
        # Uploaded files should revalidate immediately so newly uploaded files aren't replaced by previous cached ones
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    elif path.startswith("/static") or path.startswith("/images") or path.startswith("/website"):
        response.headers["Cache-Control"] = "no-cache, must-revalidate"
    return response

# Static file serving for syllabus uploads and static assets
app.mount("/static/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")

STATIC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static")
if os.path.exists(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WEBSITE_DIR = os.path.join(ROOT_DIR, "website")
IMAGES_DIR = os.path.join(STATIC_DIR, "images")
os.makedirs(IMAGES_DIR, exist_ok=True)

# Image route supporting /images/... with safe fallbacks and canonical path checks
@app.get("/images/{file_path:path}", include_in_schema=False)
def serve_images(file_path: str):
    images_root = os.path.realpath(IMAGES_DIR)
    target = os.path.realpath(os.path.join(images_root, file_path))
    if target.startswith(images_root + os.sep) and os.path.isfile(target):
        return FileResponse(target)
    # Check inside website directory
    website_root = os.path.realpath(WEBSITE_DIR)
    website_target = os.path.realpath(os.path.join(website_root, file_path))
    if website_target.startswith(website_root + os.sep) and os.path.isfile(website_target):
        return FileResponse(website_target)
    # Fallback to logo or 404
    fallback_logo = os.path.join(STATIC_DIR, "logo.jpg")
    if os.path.isfile(fallback_logo):
        return FileResponse(fallback_logo)
    return JSONResponse(status_code=404, content={"detail": "Image not found"})

if os.path.exists(WEBSITE_DIR):
    app.mount("/website", StaticFiles(directory=WEBSITE_DIR), name="website")

    @app.get("/", include_in_schema=False)
    def serve_home():
        return FileResponse(os.path.join(WEBSITE_DIR, "index.html"))

    @app.get("/programs", include_in_schema=False)
    @app.get("/programs.html", include_in_schema=False)
    def serve_programs():
        return FileResponse(os.path.join(WEBSITE_DIR, "programs.html"))

    @app.get("/academy", include_in_schema=False)
    @app.get("/academy/{slug}", include_in_schema=False)
    @app.get("/technologies", include_in_schema=False)
    @app.get("/innovation-lab", include_in_schema=False)
    @app.get("/startups", include_in_schema=False)
    @app.get("/for-business", include_in_schema=False)
    @app.get("/for-institutions", include_in_schema=False)
    @app.get("/events", include_in_schema=False)
    @app.get("/success-stories", include_in_schema=False)
    @app.get("/about", include_in_schema=False)
    def serve_website_sections(request: Request):
        path = request.url.path.strip("/")
        return RedirectResponse(url=f"/{path}")

# Custom Exception Handler for uniform error responses
@app.exception_handler(Exception)
async def custom_global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    status_code = getattr(exc, "status_code", 500)
    if status_code >= 500:
        detail = "Internal server error"
    else:
        detail = getattr(exc, "detail", "Bad request")
    code = getattr(exc, "code", "INTERNAL_SERVER_ERROR" if status_code == 500 else "BAD_REQUEST")

    return JSONResponse(
        status_code=status_code,
        content={
            "detail": detail,
            "code": code,
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "path": request.url.path
        }
    )

# Include Routers
app.include_router(auth.router, prefix=settings.API_V1_STR)
app.include_router(states.router, prefix=settings.API_V1_STR)
app.include_router(districts.router, prefix=settings.API_V1_STR)
app.include_router(institution_types.router, prefix=settings.API_V1_STR)
app.include_router(institutions.router, prefix=settings.API_V1_STR)
app.include_router(courses.router, prefix=settings.API_V1_STR)
app.include_router(programs.router, prefix=settings.API_V1_STR)
app.include_router(branches.router, prefix=settings.API_V1_STR)
app.include_router(academic_years.router, prefix=settings.API_V1_STR)
app.include_router(syllabus.router, prefix=settings.API_V1_STR)
app.include_router(daily_plan.router, prefix=settings.API_V1_STR)
app.include_router(events.router, prefix=settings.API_V1_STR)
app.include_router(information.router, prefix=settings.API_V1_STR)
app.include_router(graph_data.router, prefix=settings.API_V1_STR)
app.include_router(bulk.router, prefix=settings.API_V1_STR)
app.include_router(links.router, prefix=settings.API_V1_STR)
app.include_router(course_matrix.router, prefix=settings.API_V1_STR)
app.include_router(coaching.router, prefix=settings.API_V1_STR)
app.include_router(problem_statements.router, prefix=settings.API_V1_STR)
app.include_router(admin_users.router, prefix=settings.API_V1_STR)
app.include_router(admin_academy.router, prefix=settings.API_V1_STR)
app.include_router(admin_website.router, prefix=settings.API_V1_STR)
app.include_router(public_academy.router, prefix=settings.API_V1_STR)
app.include_router(public_website.router, prefix=settings.API_V1_STR)
app.include_router(catalog.router, prefix=settings.API_V1_STR)

@app.get("/health", tags=["Health & Keepalive"])
@app.get(f"{settings.API_V1_STR}/health", tags=["Health & Keepalive"])
@app.get(f"{settings.API_V1_STR}/ping", tags=["Health & Keepalive"])
def health_check():
    return {
        "status": "healthy",
        "project": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }

# Background Keep-Alive Self-Ping Loop (Optional via environment variables)
async def self_keep_alive_loop():
    public_url = os.getenv("APP_PUBLIC_URL")
    if not public_url:
        return

    import urllib.request
    ping_target = f"{public_url.rstrip('/')}/health"
    logger.info(f"⚡ Keep-Alive self-pinger initialized targeting {ping_target}")

    while True:
        await asyncio.sleep(600) # Ping every 10 minutes (600 seconds)
        try:
            req = urllib.request.Request(ping_target, headers={'User-Agent': 'EduTrack-SelfPinger/1.0'})
            with urllib.request.urlopen(req, timeout=10) as response:
                if response.status == 200:
                    logger.info("⚡ Keep-alive self-ping successful.")
        except Exception as e:
            logger.warning(f"⚡ Keep-alive self-ping failed: {e}")

@app.on_event("startup")
def start_daily_plan_worker():
    daily_plan_worker.start()

@app.on_event("startup")
async def start_keep_alive():
    if os.getenv("ENABLE_KEEP_ALIVE", "false").lower() in ("true", "1", "yes"):
        asyncio.create_task(self_keep_alive_loop())

