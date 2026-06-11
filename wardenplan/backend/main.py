import os
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)
logger = logging.getLogger("wanderplan")

from database import engine
from models.models import Base

Base.metadata.create_all(bind=engine)

def run_migrations():
    migrations = [
        "ALTER TABLE waypoints ADD COLUMN IF NOT EXISTS segment_mode VARCHAR(20)",
        "ALTER TABLE waypoints ADD COLUMN IF NOT EXISTS address TEXT",
        "ALTER TABLE waypoints ADD COLUMN IF NOT EXISTS category VARCHAR(50)",
        "ALTER TABLE waypoints ADD COLUMN IF NOT EXISTS is_start BOOLEAN DEFAULT FALSE",
        "ALTER TABLE waypoints ADD COLUMN IF NOT EXISTS is_end BOOLEAN DEFAULT FALSE",
        "ALTER TABLE waypoints ADD COLUMN IF NOT EXISTS route_distance FLOAT",
        "ALTER TABLE waypoints ADD COLUMN IF NOT EXISTS route_duration FLOAT",
    ]
    with engine.begin() as conn:
        for sql in migrations:
            try:
                conn.execute(text(sql))
            except Exception as e:
                logger.debug(f"Migration skipped: {e}")

try:
    run_migrations()
    logger.info("Migrations applied")
except Exception as e:
    logger.warning(f"Migration error: {e}")

app = FastAPI(
    title="WanderPlan API",
    description="REST API для планировщика путешествий",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from routers.auth         import router as auth_router
from routers.users        import router as users_router
from routers.trips        import router as trips_router
from routers.waypoints    import router as waypoints_router
from routers.participants import router as participants_router

app.include_router(auth_router,         prefix="/api/auth",                         tags=["Auth"])
app.include_router(users_router,        prefix="/api/users",                        tags=["Users"])
app.include_router(trips_router,        prefix="/api/trips",                        tags=["Trips"])
app.include_router(waypoints_router,    prefix="/api/trips/{trip_id}/waypoints",    tags=["Waypoints"])
app.include_router(participants_router, prefix="/api/trips/{trip_id}/participants", tags=["Participants"])


@app.get("/", tags=["Health"])
def root():
    return {"status": "ok", "service": "WanderPlan API v1.0"}


@app.get("/health", tags=["Health"])
def health():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "healthy", "db": "connected"}
    except Exception as e:
        return {"status": "degraded", "db": str(e)}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
