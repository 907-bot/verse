import os
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from src.api.routes.world   import router as world_router
from src.api.routes.agents  import router as agents_router
from src.api.routes.faction import router as faction_router
from src.api.routes.blender import router as blender_router
from src.api.routes.vr      import router as vr_router
from src.api.routes.cv      import router as cv_router
from src.api.routes.watch   import router as watch_router
from src.api.websocket_hub  import manager, world_ws_endpoint, agent_ws_endpoint
from fastapi.staticfiles import StaticFiles

logger = logging.getLogger("API")

# ---------------------------------------------------------------------------
# Allowed origins for CORS.  Set CORS_ORIGINS env-var (comma-separated) to
# tighten this in production (e.g. "http://localhost:3000,https://myapp.com").
# ---------------------------------------------------------------------------
_raw_origins = os.environ.get("CORS_ORIGINS", "*")
ALLOWED_ORIGINS = (
    ["*"] if _raw_origins == "*"
    else [o.strip() for o in _raw_origins.split(",") if o.strip()]
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown lifecycle handler."""
    logger.info("=== OmniVerse-X API starting up ===")
    # Ensure export directory exists
    try:
        os.makedirs("export", exist_ok=True)
    except Exception as e:
        logger.warning(f"Failed to create export directory: {e}")

    # Pre-warm DB connections (fail silently — mock fallbacks handle it)
    try:
        from src.database.postgres_client import PostgresSimulationManager
        from src.database.redis_client import RedisSimulationCache
        PostgresSimulationManager()
        RedisSimulationCache()
        logger.info("DB connections warmed up successfully.")
    except Exception as e:
        logger.warning(f"DB warm-up failed (using mock fallbacks): {e}")
    yield
    logger.info("=== OmniVerse-X API shutting down ===")


app = FastAPI(
    title="OmniVerse-X Simulation API",
    description=(
        "REST + WebSocket API for the OmniVerse-X simulation engine. "
        "Exposes world state, NPC agents, and faction civilization data."
    ),
    version="0.4.0",
    lifespan=lifespan,
)

# ── CORS ─────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── REST Routers ──────────────────────────────────────────────────────────────
app.include_router(world_router)
app.include_router(agents_router)
app.include_router(faction_router)
app.include_router(blender_router)
app.include_router(vr_router)
app.include_router(cv_router)
app.include_router(watch_router)

# Mount Static Files for 3D model downloads
app.mount("/export", StaticFiles(directory="export"), name="export")

# Mount World Viewer
app.mount("/static", StaticFiles(directory="static"), name="static")


# ── WebSocket Endpoints ───────────────────────────────────────────────────────

@app.websocket("/ws/world")
async def websocket_world(websocket: WebSocket):
    """
    Live world tick stream.
    Connect to receive every simulation tick event as a JSON payload.
    Use POST /world/tick to manually advance the simulation.
    """
    await world_ws_endpoint(websocket)


@app.websocket("/ws/agent/{agent_id}")
async def websocket_agent(websocket: WebSocket, agent_id: str):
    """
    Per-agent cognitive event stream.
    Connect to receive reasoning monologue + action output for a specific NPC.
    """
    await agent_ws_endpoint(websocket, agent_id)


# ── Health Check ──────────────────────────────────────────────────────────────

@app.get("/health", tags=["Meta"])
def health():
    """Returns API liveness status and version."""
    return {"status": "ok", "version": app.version}


@app.get("/", tags=["Meta"])
def root():
    """API root — redirects to 3D world viewer."""
    return RedirectResponse(url="/static/index.html")
