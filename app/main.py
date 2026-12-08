from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException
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
        print(f"⚠️ DB startup failed (app still boots): {e}")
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


def _unpack(raw):
    """Adapt to ingestion returning 5 (old) or 6 (new) values."""
    if len(raw) == 6:
        dates, hist, soil_hist, rain14, soil_now, is_mock = raw
    else:
        dates, hist, soil_hist, rain14, soil_now = raw
        is_mock = False
    return dates, hist, soil_hist, rain14, soil_now, is_mock


def _compute(c, dates, hist, soil_hist, rain14, soil_now, is_mock):
    """Adapt to engine accepting (or not) the is_mock_data flag."""
    try:
        return compute_risk(c, dates, hist, soil_hist, rain14, soil_now,
                            is_mock_data=is_mock)
    except TypeError:
        return compute_risk(c, dates, hist, soil_hist, rain14, soil_now)


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "floodwatch-engine"}


@app.get("/risk/{catchment_id}")
async def get_risk(catchment_id: str):
    c = get_catchment(catchment_id)
    if not c:
        raise HTTPException(status_code=404, detail="Catchment not found")
    raw = await catchment_raw(c)
    dates, hist, soil_hist, rain14, soil_now, is_mock = _unpack(raw)
    return _compute(c, dates, hist, soil_hist, rain14, soil_now, is_mock)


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
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    finally:
        db.close()