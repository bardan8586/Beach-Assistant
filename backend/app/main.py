"""
FastAPI Main Application
=========================
Backend server for Beach Safety Monitor.

This is the entry point for the backend API server.
It initializes FastAPI, connects to MongoDB, and registers all routes.
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from contextlib import asynccontextmanager
import asyncio
import logging

from app.config import settings
from app.database import database
from app.routes import swimmers_router, ingest_router, websocket_router, alerts_router, cameras_router, video_router, coastal_router
from app.utils.logger import setup_logging

# Setup logging
setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan events
    
    Handles startup and shutdown:
    - Startup: Connect to MongoDB, initialize services
    - Shutdown: Close database connections
    """
    # Startup
    logger.info("🚀 Starting Beach Safety Monitor Backend...")
    if settings.ENVIRONMENT.lower() == "production" and not settings.INGEST_TOKEN:
        raise RuntimeError("INGEST_TOKEN must be set when ENVIRONMENT=production")
    if not settings.INGEST_TOKEN:
        logger.warning("⚠ INGEST_TOKEN not set: /api/data/ingest is unauthenticated (dev only)")
    
    try:
        # Connect to MongoDB (non-blocking, won't fail if connection fails)
        try:
            if await database.connect():
                logger.info("✓ MongoDB connected")
        except Exception as e:
            logger.warning(f"⚠ MongoDB connection failed (continuing anyway): {e}")
            logger.warning("⚠ API will work but database operations will fail")
        
        yield  # Application runs here
        
    finally:
        # Shutdown
        logger.info("🛑 Shutting down Beach Safety Monitor Backend...")
        await database.disconnect()


# Create FastAPI application
app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.0.0",
    description="Backend API for real-time beach safety monitoring with AI",
    lifespan=lifespan
)


# Configure CORS (allow frontend to connect)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],  # Allow all HTTP methods
    allow_headers=["*"],  # Allow all headers
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Log 422 validation errors (e.g. ingest payload mismatch) so we can fix schema."""
    logger.warning(
        "Validation error on %s %s: %s",
        request.method,
        request.url.path,
        exc.errors(),
    )
    from fastapi.responses import JSONResponse
    return JSONResponse(status_code=422, content={"detail": exc.errors()})


# Register API routes
app.include_router(swimmers_router, prefix=settings.API_PREFIX)
app.include_router(ingest_router, prefix=settings.API_PREFIX)
app.include_router(alerts_router, prefix=settings.API_PREFIX)
app.include_router(cameras_router, prefix=settings.API_PREFIX)
app.include_router(video_router, prefix=settings.API_PREFIX)  # Video upload & processing
app.include_router(coastal_router, prefix=settings.API_PREFIX)  # Live coastal / marine context (Open-Meteo)
app.include_router(websocket_router)  # WebSocket doesn't use /api prefix


@app.get("/")
async def root():
    """
    Root endpoint - API health check
    
    Returns basic info about the API.
    """
    return {
        "message": "Beach Safety Monitor API",
        "version": "1.0.0",
        "status": "online",
        "docs": "/docs"
    }


@app.get("/health")
async def health_check():
    """
    Health check endpoint
    
    Used by load balancers and monitoring tools.
    """
    db_status = "disconnected"
    if database.client is not None:
        try:
            await asyncio.wait_for(database.client.admin.command("ping"), timeout=2.0)
            db_status = "connected"
        except Exception:
            db_status = "unreachable"

    return {
        "status": "healthy" if db_status == "connected" else "degraded",
        "database": db_status,
        "model": _model_label(),
    }


def _model_label() -> str:
    """What the worker will load. Does not download weights."""
    import os

    if os.getenv("MODEL_URL", "").strip():
        return "MODEL_URL"
    repo = os.getenv("HF_MODEL_REPO", "").strip()
    if repo:
        filename = os.getenv("HF_MODEL_FILENAME", "best.pt").strip() or "best.pt"
        return f"{repo}/{filename}"
    name = os.getenv("MODEL_NAME", "").strip()
    if name:
        return name
    if os.getenv("INFERENCE_BACKEND", "").strip().lower() == "onnx":
        return "yolov8n.onnx"
    return "yolov8n.pt"


if __name__ == "__main__":
    import uvicorn
    
    # Run server with WebSocket support
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,  # Auto-reload on code changes in debug mode
        log_level="info",
        ws="auto"  # Enable WebSocket support
    )

