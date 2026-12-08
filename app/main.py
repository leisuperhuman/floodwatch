from contextlib import asynccontextmanager
from typing import Optional
import os
import psycopg

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.config import CATCHMENTS
from app.db import SessionLocal, Farmer, normalize_phone, valid_phone


def get_catchment(cid: str):
    return next((c for c in CATCHMENTS if c["id"] == cid), None)


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("✅ Flood Watch API starting...")
    yield


app = FastAPI(title="Flood Watch API", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class FarmerRegister(BaseModel):
    phone: str
    name: Optional[str] = None
    language: str = "ny"
    catchment_id: str
    crops: Optional[str] = None


# --- Endpoints ---

@app.get("/health")
def health_check():
    return {"status": "ok", "service": "floodwatch-engine"}


@app.get("/catchments")
def list_catchments():
    return [
        {"id": c["id"], "name": c.get("name_en", c["id"]), "lat": c["lat"], "lon": c["lon"]}
        for c in CATCHMENTS
    ]


@app.get("/risk/{catchment_id}")
async def risk(catchment_id: str):
    """Reads pre-calculated risk data from Neon database."""
    c = get_catchment(catchment_id)
    if not c:
        raise HTTPException(status_code=404, detail="Catchment not found")

    # Get DATABASE_URL from environment (set in Render)
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        return {
            "overall_level": "unknown",
            "overall_color": "grey",
            "data_status": "config_error",
            "message": "DATABASE_URL not set in Render environment variables."
        }

    try:
        # Connect directly to Neon using psycopg
        with psycopg.connect(database_url) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT score, level, rain7, soil, updated_at FROM risk_cache WHERE catchment_id = %s",
                    (catchment_id,)
                )
                row = cur.fetchone()
    except Exception as e:
        return {
            "overall_level": "unknown",
            "overall_color": "grey",
            "data_status": "db_error",
            "message": f"Database connection failed: {str(e)}"
        }

    if not row:
        return {
            "overall_level": "unknown",
            "overall_color": "grey",
            "data_status": "waiting_for_scheduler",
            "message": "No data found. The daily scheduler hasn't run yet."
        }

    level = row[1]
    color = "green" if level == "low" else ("orange" if level == "moderate" else "red")

    return {
        "horizon_7d": {
            "river_flood": {"score": row[0], "level": level, "color": color},
            "waterlogging": {"score": row[0], "level": level, "color": color}
        },
        "overall_level": level,
        "overall_color": color,
        "drivers": {
            "rain_7d_mm": row[2],
            "soil_now_m3m3": row[3]
        },
        "data_status": "live_from_db",
        "updated_at": str(row[4]),
    }


@app.post("/farmers", status_code=201)
def register_farmer(farmer: FarmerRegister):
    db = SessionLocal()
    try:
        phone = normalize_phone(farmer.phone)
        if not valid_phone(phone):
            raise HTTPException(status_code=400, detail="Invalid phone format")
        new_farmer = Farmer(
            phone=phone, name=farmer.name, language=farmer.language,
            catchment_id=farmer.catchment_id, crops=farmer.crops
        )
        db.add(new_farmer)
        db.commit()
        db.refresh(new_farmer)
        return {"message": "Farmer registered", "id": new_farmer.id}
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()


@app.get("/farmers")
def list_farmers(catchment_id: Optional[str] = None):
    db = SessionLocal()
    try:
        query = db.query(Farmer)
        if catchment_id:
            query = query.filter(Farmer.catchment_id == catchment_id)
        return query.all()
    finally:
        db.close()