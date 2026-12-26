import asyncio
import logging
import time
from collections import defaultdict
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from sqlalchemy import func, select

from app import database
from app.config import get_settings
from app.mcp_server import McpSubAppHolder
from app.models.catalog import Restaurant
from app.routers import (
    auth_router,
    cart_router,
    catalog_router,
    chat_router,
    eval_router,
    group_orders_router,
    orders_router,
    profile_router,
)
from app.services.dataset_importer import import_dataset
from app.services.order_service import advance_all_active_orders
from app.services.regional_extension_seed import import_andhra_pradesh_extension

logger = logging.getLogger("twiggy")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)


class InMemoryRateLimiter:
    def __init__(self, max_per_minute: int):
        self.max_per_minute = max_per_minute
        self._hits: dict[str, list[float]] = defaultdict(list)

    def allow(self, key: str) -> bool:
        if self.max_per_minute <= 0:
            return True
        now = time.monotonic()
        cutoff = now - 60.0
        bucket = [t for t in self._hits[key] if t > cutoff]
        if len(bucket) >= self.max_per_minute:
            self._hits[key] = bucket
            return False
        bucket.append(now)
        self._hits[key] = bucket
        return True


def _ensure_schema_and_seed() -> None:
    database.Base.metadata.create_all(bind=database.engine)
    db = database.SessionLocal()
    try:
        count = db.scalar(select(func.count(Restaurant.id))) or 0
        if count == 0:
            stats = import_dataset(db)
            logger.info("Seeded dataset automatically: %s", stats)
        elif db.get(Restaurant, "R121") is None:
            ap_stats = import_andhra_pradesh_extension(db)
            logger.info("Seeded Andhra Pradesh regional kitchens: %s", ap_stats)
    finally:
        db.close()


def _validate_production_secret(settings) -> None:
    weak_prefixes = ("dev-insecure", "change-me", "replace-with")
    is_weak = len(settings.secret_key) < 32 or settings.secret_key.startswith(weak_prefixes)
    if settings.app_env.lower() == "production" and is_weak:
        msg = "Weak or default SECRET_KEY configured in production mode. Set a random >=32-char SECRET_KEY."
        if settings.require_strong_secret:
            raise RuntimeError(msg)
        logger.critical(msg)


def create_app(start_background_tasks: bool = True) -> FastAPI:
    settings = get_settings()
    _validate_production_secret(settings)
    rate_limiter = InMemoryRateLimiter(settings.rate_limit_per_minute)
    mcp_holder = McpSubAppHolder()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        _ensure_schema_and_seed()
        stop_event = asyncio.Event()
        sim_task = None

        async def order_simulator_loop():
            step = settings.order_simulator_step_seconds
            while not stop_event.is_set():
                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=max(step, 1))
                except asyncio.TimeoutError:
                    db = database.SessionLocal()
                    try:
                        advanced = advance_all_active_orders(db, min_age_seconds=step)
                        if advanced:
                            logger.info("Order simulator advanced orders: %s", advanced)
                    except Exception as exc:
                        logger.exception("Order simulator error: %s", exc)
                    finally:
                        db.close()

        if start_background_tasks and settings.order_simulator_step_seconds > 0:
            sim_task = asyncio.create_task(order_simulator_loop())

        try:
            async with mcp_holder.lifespan():
                yield
        finally:
            stop_event.set()
            if sim_task is not None:
                await sim_task

    app = FastAPI(
        title="Twiggy Commerce + MCP + Genie API",
        version="1.0.0",
        description="Production-grade AI food ordering backend for India AI Open Round 2.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def rate_limit_and_timing_middleware(request: Request, call_next):
        start = time.perf_counter()
        if request.url.path.startswith("/api/") and settings.app_env != "test":
            client_ip = request.client.host if request.client else "unknown"
            if not rate_limiter.allow(client_ip):
                return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded."})
        try:
            response = await call_next(request)
        except Exception as exc:
            logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, exc)
            return JSONResponse(status_code=500, content={"detail": "Internal server error."})
        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        response.headers["X-Process-Time-Ms"] = str(elapsed_ms)
        return response

    @app.get("/ping", tags=["Health"])
    def ping():
        """Lightweight Render keep-alive endpoint (does not wake Neon PostgreSQL)."""
        return {"status": "awake"}

    @app.get("/health", tags=["Health"])
    def health():
        db = None
        try:
            db = database.SessionLocal()
            rest_count = db.scalar(select(func.count(Restaurant.id))) or 0
            return {"status": "ok", "restaurants_loaded": rest_count}
        except Exception as exc:
            logger.error("Health check database error: %s", exc)
            return JSONResponse(status_code=503, content={"status": "unhealthy", "database": "unavailable"})
        finally:
            if db is not None:
                db.close()

    app.include_router(auth_router)
    app.include_router(eval_router)
    app.include_router(profile_router)
    app.include_router(catalog_router)
    app.include_router(cart_router)
    app.include_router(orders_router)
    app.include_router(group_orders_router)
    app.include_router(chat_router)

    class _McpAsgiResponse(Response):
        async def __call__(self, scope, receive, send):
            await mcp_holder.handle_asgi(scope, receive, send)

    @app.api_route("/mcp", methods=["GET", "POST", "DELETE"], include_in_schema=False)
    @app.api_route("/mcp/", methods=["GET", "POST", "DELETE"], include_in_schema=False)
    async def mcp_endpoint(request: Request):
        return _McpAsgiResponse()

    return app


app = create_app()
