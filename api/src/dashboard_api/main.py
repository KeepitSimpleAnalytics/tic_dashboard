"""FastAPI application entry point with Socket.IO support."""

import socketio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .deps import get_clickhouse_client
from .routes import coverage, filters, medicare, network, procedures, rates, scorecards

# Create Socket.IO server
sio = socketio.AsyncServer(
    async_mode="asgi",
    cors_allowed_origins="*",
    logger=True,
)

# Create FastAPI app
app = FastAPI(
    title="Raleigh Transparency Studio API",
    description="Healthcare price transparency analytics API",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Configure CORS
settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(filters.router, prefix="/api", tags=["Filters"])
app.include_router(rates.router, prefix="/api", tags=["Rates"])
app.include_router(network.router, prefix="/api", tags=["Network"])
app.include_router(medicare.router, prefix="/api", tags=["Medicare"])
app.include_router(scorecards.router, prefix="/api", tags=["Scorecards"])
app.include_router(procedures.router, prefix="/api", tags=["Procedures"])
app.include_router(coverage.router, prefix="/api", tags=["Coverage"])


@app.get("/health")
async def health_check() -> dict:
    """Health check endpoint."""
    try:
        client = get_clickhouse_client()
        result = client.query("SELECT 1")
        ch_status = "connected" if result.result_rows else "error"
    except Exception as e:
        ch_status = f"error: {e}"

    return {
        "status": "healthy",
        "clickhouse": ch_status,
        "version": "0.1.0",
    }


@app.get("/")
async def root() -> dict:
    """Root endpoint with API info."""
    return {
        "name": "Raleigh Transparency Studio API",
        "version": "0.1.0",
        "docs": "/docs",
    }


# Socket.IO event handlers
@sio.event
async def connect(sid: str, environ: dict) -> None:
    """Handle client connection."""
    print(f"Client connected: {sid}")


@sio.event
async def disconnect(sid: str) -> None:
    """Handle client disconnection."""
    print(f"Client disconnected: {sid}")


@sio.event
async def subscribe_filters(sid: str, data: dict) -> None:
    """Subscribe to filter updates for a specific view."""
    room = data.get("room", "default")
    await sio.enter_room(sid, room)
    await sio.emit("subscribed", {"room": room}, to=sid)


@sio.event
async def filter_change(sid: str, data: dict) -> None:
    """Broadcast filter changes to room members."""
    room = data.get("room", "default")
    await sio.emit("filter_update", data, room=room, skip_sid=sid)


# Mount Socket.IO to FastAPI
socket_app = socketio.ASGIApp(sio, app)

# For uvicorn, use this combined app
app = socket_app  # type: ignore
