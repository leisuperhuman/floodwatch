from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.config import CATCHMENTS, get_catchment
from app.ingestion import catchment_raw
from app.engine import compute_risk
from app.db import init_db, SessionLocal, Farmer, normalize_phone, valid_phone


# --- Database Setup ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Flood Watch API",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Models ---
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


@app.get("/risk/{catchment_id}")
async def get_risk(catchment_id: str):
    c = get_catchment(catchment_id)
    if not c:
        raise HTTPException(status_code=404, detail="Catchment not found")

    # Unpack the 6 values (including the new is_mock flag)
    dates, hist, soil_hist, rain14, soil_now, is_mock = await catchment_raw(c)
    return compute_risk(c, dates, hist, soil_hist, rain14, soil_now, is_mock_data=is_mock)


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
    finally:
        db.close()