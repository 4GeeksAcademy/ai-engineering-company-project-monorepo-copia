import logging
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from sqlmodel import SQLModel

from init_db import initialize_database
from app.auth.router import router as auth_router
from app.auth.users_router import router as users_router
from app.auth.profiles_router import router as profiles_router
from app.suppliers.router import router as suppliers_router
from app.incidents.router import router as incidents_router
from app.routers.inventory import router as inventory_router
from app.models import MedicalSupply, SupplyDelivery, SupplyConsumption
from app.core.database import engine

logging.basicConfig(level=logging.INFO)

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
app.include_router(inventory_router)


@app.on_event("startup")
def initialize_database_on_startup():
    initialize_database()
    SQLModel.metadata.create_all(engine)


@app.get("/")
def root():
    return {"message": "API de Proveedores HealthCore funcionando"}


if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
