from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.config import CATCHMENTS
from app.ingestion import catchment_raw
from app.engine import compute_risk
from app.db import SessionLocal, Farmer, normalize_phone, valid_phone


def get_catchment(cid: str):
    return next((c for c in CATCHMENTS if c["id"] == cid), None)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        from app.db import init_db
        init_db()
        print("✅ Database connected and tables ready.")
    except Exception as e:
        print(f"⚠️ DB startup warning: {e}")
    yield


app = FastAPI(title="Flood Watch API", version="1.0.0", lifespan=lifespan)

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


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "floodwatch-engine"}


@app.get("/catchments")
def list_catchments():
    """Returns the list of all pilot catchments for the dashboard."""
    return [
        {
            "id": c["id"],
            "name": c.get("name_en", c["id"]),
            "lat": c["lat"],
            "lon": c["lon"]
        }
        for c in CATCHMENTS
    ]


@app.get("/risk/{catchment_id}")
async def get_risk(catchment_id: str, refresh: bool = Query(False)):
    c = get_catchment(catchment_id)
    if not c:
        raise HTTPException(status_code=404, detail="Catchment not found")

    # THE FIX: If refresh=true, clear the cache for this catchment
    if refresh:
        from app.ingestion import _raw_cache
        key = c.get("id") or c.get("name_en")
        if key in _raw_cache:
            del _raw_cache[key]
            print(f"🧹 Cache cleared for {key} - forcing fresh data fetch")

    raw = await catchment_raw(c)

    # Defensive unpacking: handles both old (5 items) and new (6 items) ingestion
    if len(raw) == 6:
        dates, hist, soil_hist, rain14, soil_now, is_mock = raw
    else:
        dates, hist, soil_hist, rain14, soil_now = raw
        is_mock = False

    # Defensive call: handles both old and new engine signatures
    try:
        return compute_risk(c, dates, hist, soil_hist, rain14, soil_now, is_mock_data=is_mock)
    except TypeError:
        return compute_risk(c, dates, hist, soil_hist, rain14, soil_now)


@app.post("/farmers", status_code=201)
def register_farmer(farmer: FarmerRegister):
    db = SessionLocal()
    try:
        phone = normalize_phone(farmer.phone)
        if not valid_phone(phone):
            raise HTTPException(status_code=400, detail="Invalid phone format")
        new_farmer = Farmer(
            phone=phone,
            name=farmer.name,
            language=farmer.language,
            catchment_id=farmer.catchment_id,
            crops=farmer.crops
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