from api.incidents.router import router as incidents_router
from api.incidents.db import init_db as init_incidents_db
import sys
import traceback
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from routes.auth import router as auth_router
from routes.profiles import router as profiles_router
from routes.suppliers import router as suppliers_router
from routes.users import router as users_router
from init_db import initialize_database

# ── Ensure API src is importable (needed for incidents endpoints) ─
_API_SRC = Path(__file__).resolve().parent / "src"
if str(_API_SRC) not in sys.path:
    sys.path.insert(0, str(_API_SRC))


app = FastAPI(title="HealthCore Supplier Directory API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(suppliers_router)
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(profiles_router)
app.include_router(incidents_router)


# ── Global 500 handler (no stack trace to client) ─────────────────

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    traceback.print_exc()  # logged server-side
    return JSONResponse(
        status_code=500,
        content={"error": {"field": None,
                           "message": "Something went wrong. Please try again."}},
    )


@app.on_event("startup")
def initialize_database_on_startup():
    initialize_database()
    init_incidents_db()


@app.get("/")
def root():
    return {"message": "API de Proveedores HealthCore funcionando"}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
