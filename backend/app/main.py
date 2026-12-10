import os
from contextlib import asynccontextmanager

from app import dotenv_loader  # noqa: F401  (avant tout : variables du .env)
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import models  # noqa: F401  (enregistre les tables)
from app.db import Base, engine, get_db
from app.routers import activities, assistant, auth, flights, hotels, itineraries, trips


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


APP_VERSION = "0.2.0"

app = FastAPI(title="MultiAgent Travel Planner", version=APP_VERSION, lifespan=lifespan)

CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in CORS_ORIGINS],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(assistant.router)
app.include_router(activities.router)
app.include_router(flights.router)
app.include_router(hotels.router)
app.include_router(itineraries.router)
app.include_router(trips.router)


@app.get("/health")
def health(db: Session = Depends(get_db)):
    """État de l'API et de la base de données (503 si la base ne répond pas)."""
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse(
            status_code=503,
            content={"status": "degraded", "database": "unavailable", "version": APP_VERSION},
        )
    return {"status": "ok", "database": "ok", "version": APP_VERSION}
