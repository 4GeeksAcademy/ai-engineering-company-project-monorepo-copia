import logging
import time
import uuid

import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from init_db import initialize_database
from app.auth.router import router as auth_router
from app.auth.users_router import router as users_router
from app.auth.profiles_router import router as profiles_router
from app.suppliers.router import router as suppliers_router
from app.incidents.router import router as incidents_router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("healthcore.timing")

app = FastAPI(title="HealthCore Supplier Directory API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Timing middleware (FASE 1 — Medición) ──────────────────────────────
@app.middleware("http")
async def timing_middleware(request: Request, call_next):
    request_id = str(uuid.uuid4())[:8]
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000
    logger.info(
        "TIMING request_id=%s method=%s path=%s status=%d elapsed_ms=%.2f",
        request_id,
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
    )
    response.headers["X-Request-Id"] = request_id
    response.headers["X-Timing-Ms"] = f"{elapsed_ms:.2f}"
    return response

app.include_router(suppliers_router)
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(profiles_router)
app.include_router(incidents_router)


@app.on_event("startup")
def initialize_database_on_startup():
    initialize_database()


@app.get("/")
def root():
    return {"message": "API de Proveedores HealthCore funcionando"}


if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
