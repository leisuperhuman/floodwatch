from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, Depends, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.config import CATCHMENTS, get_catchment, find_nearest_catchment
from app.ingestion import catchment_raw
from app.engine import compute_risk
from app.advisory import build_advisory
from app.db import init_db, SessionLocal, Farmer, normalize_phone, valid_phone


# --- Database Setup ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Initialize the database tables
    init_db()
    yield
    # Shutdown: (optional cleanup)


app = FastAPI(
    title="Flood Watch API",
    description="Live multi-layer hydrological risk engine for Malawi pilot catchments.",
    version="1.0.0",
    lifespan=lifespan
)

# Allow all origins for development/dashboard
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Pydantic Models for POST requests ---
class FarmerRegister(BaseModel):
    phone: str
    name: Optional[str] = None
    language: str = "ny"
    catchment_id: str
    crops: Optional[str] = None


class TestAlertRequest(BaseModel):
    phone: str
    catchment_id: str
    language: str = "ny"


# --- Endpoints ---

@app.get("/health")
def health_check():
    return {"status": "ok", "service": "floodwatch-engine"}


@app.get("/catchments")
def list_catchments():
    return [{"id": c["id"], "name": c["name_en"], "lat": c["lat"], "lon": c["lon"]} for c in CATCHMENTS]


@app.get("/risk/{catchment_id}")
async def get_risk(catchment_id: str):
    c = get_catchment(catchment_id)
    if not c:
        raise HTTPException(status_code=404, detail="Catchment not found")

    # Unpack the 6 values (including the new is_mock flag)
    dates, hist, soil_hist, rain14, soil_now, is_mock = await catchment_raw(c)
    return compute_risk(c, dates, hist, soil_hist, rain14, soil_now, is_mock_data=is_mock)


@app.get("/risk/at")
async def get_risk_at_location(lat: float = Query(...), lon: float = Query(...)):
    c, distance_km = find_nearest_catchment(lat, lon)
    if not c:
        raise HTTPException(status_code=404, detail="No catchment found near these coordinates")

    dates, hist, soil_hist, rain14, soil_now, is_mock = await catchment_raw(c)
    risk = compute_risk(c, dates, hist, soil_hist, rain14, soil_now, is_mock_data=is_mock)

    # Add coverage context for the public app
    risk["coverage"] = "pilot-calibrated" if distance_km < 15 else "open-data-estimate"
    risk["distance_to_nearest_catchment_km"] = round(distance_km, 1)
    return risk


@app.get("/advisory/{catchment_id}")
async def get_advisory(catchment_id: str):
    c = get_catchment(catchment_id)
    if not c:
        raise HTTPException(status_code=404, detail="Catchment not found")

    dates, hist, soil_hist, rain14, soil_now, is_mock = await catchment_raw(c)
    risk = compute_risk(c, dates, hist, soil_hist, rain14, soil_now, is_mock_data=is_mock)
    return build_advisory(c, risk)


@app.get("/advisory/at")
async def get_advisory_at_location(lat: float = Query(...), lon: float = Query(...)):
    c, _ = find_nearest_catchment(lat, lon)
    if not c:
        raise HTTPException(status_code=404, detail="No catchment found near these coordinates")

    dates, hist, soil_hist, rain14, soil_now, is_mock = await catchment_raw(c)
    risk = compute_risk(c, dates, hist, soil_hist, rain14, soil_now, is_mock_data=is_mock)
    return build_advisory(c, risk)


# --- Farmer Registration ---

@app.post("/farmers", status_code=201)
def register_farmer(farmer: FarmerRegister):
    db = SessionLocal()
    try:
        phone = normalize_phone(farmer.phone)
        if not valid_phone(phone):
            raise HTTPException(status_code=400, detail="Invalid phone format. Use +265XXXXXXXXX")

        existing = db.query(Farmer).filter(Farmer.phone == phone).first()
        if existing:
            raise HTTPException(status_code=409, detail="Farmer already registered with this phone")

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
        return {"message": "Farmer registered successfully", "id": new_farmer.id}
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


# --- Test SMS Endpoint ---
@app.post("/alerts/test")
def send_test_alert(req: TestAlertRequest):
    # This is a placeholder for the actual SMS delivery logic
    # In production, this would call the delivery.py module
    return {
        "message": "Test alert queued",
        "phone": req.phone,
        "catchment": req.catchment_id,
        "language": req.language
    }