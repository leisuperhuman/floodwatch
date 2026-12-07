import math
from fastapi import FastAPI, HTTPException, Form, Response
from pydantic import BaseModel

from app.config import CATCHMENTS, get_catchment
from app.ingestion import catchment_data, catchment_raw
from app.engine import compute_risk
from app.advisory import build_advisory
from app.delivery import send_sms
from app.ussd import handle_ussd
from app.db import SessionLocal, Farmer, init_db, normalize_phone, valid_phone

init_db()

app = FastAPI(title="Flood Watch Engine", version="0.9.2")


# --- Helpers ---
def haversine(lat1, lon1, lat2, lon2):
    """Calculate distance in km between two lat/lon points."""
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def get_nearest_catchment(lat: float, lon: float):
    """Find the closest pilot catchment to a given point."""
    return min(CATCHMENTS, key=lambda c: haversine(lat, lon, c['lat'], c['lon']))


# --- Models ---
class FarmerCreate(BaseModel):
    phone: str
    name: str | None = None
    language: str = "ny"
    catchment_id: str
    crops: str | None = None


class AlertTest(BaseModel):
    phone: str
    catchment_id: str
    language: str = "ny"


def _out(f: Farmer) -> dict:
    return {
        "id": f.id, "phone": f.phone, "name": f.name,
        "language": f.language, "catchment_id": f.catchment_id,
        "crops": f.crops, "active": f.active,
    }


# --- Core Endpoints ---
@app.get("/health")
def health():
    return {"status": "ok", "service": "floodwatch-engine"}


@app.get("/catchments")
def catchments():
    return {"count": len(CATCHMENTS), "catchments": CATCHMENTS}


@app.get("/data/{catchment_id}")
async def data(catchment_id: str):
    c = get_catchment(catchment_id)
    if c is None: raise HTTPException(status_code=404, detail="unknown catchment")
    return await catchment_data(c)


# --- FIXED: Public Location Endpoints (Door 1) ---
# MUST be placed BEFORE the {catchment_id} routes so FastAPI doesn't confuse "at" with a catchment name.

@app.get("/risk/at")
async def risk_at(lat: float, lon: float):
    """Calculate risk for any GPS point by borrowing the nearest catchment's exposure factors."""
    nearest = get_nearest_catchment(lat, lon)
    dist_km = haversine(lat, lon, nearest['lat'], nearest['lon'])

    dates, hist, soil_hist, rain14, soil_now = await catchment_raw(nearest)
    risk = compute_risk(nearest, dates, hist, soil_hist, rain14, soil_now)

    # Add location context
    risk["query_location"] = {"lat": lat, "lon": lon}
    risk["nearest_catchment"] = nearest["name_en"]
    risk["distance_to_catchment_km"] = round(dist_km, 1)
    risk["coverage"] = "pilot-calibrated" if dist_km < 50 else "open-data-estimate"
    return risk


@app.get("/advisory/at")
async def advisory_at(lat: float, lon: float, language: str = "en"):
    """Generate an advisory for any GPS point."""
    if language not in ("en", "ny"): raise HTTPException(status_code=422, detail="language must be 'en' or 'ny'")
    nearest = get_nearest_catchment(lat, lon)
    dist_km = haversine(lat, lon, nearest['lat'], nearest['lon'])

    dates, hist, soil_hist, rain14, soil_now = await catchment_raw(nearest)
    risk = compute_risk(nearest, dates, hist, soil_hist, rain14, soil_now)
    adv = build_advisory(nearest, risk)

    adv["query_location"] = {"lat": lat, "lon": lon}
    adv["nearest_catchment"] = nearest["name_en"]
    adv["distance_to_catchment_km"] = round(dist_km, 1)
    return adv


# --- Catchment-Specific Endpoints (Now safely below the /at routes) ---
@app.get("/risk/{catchment_id}")
async def risk(catchment_id: str):
    c = get_catchment(catchment_id)
    if c is None: raise HTTPException(status_code=404, detail="unknown catchment")
    dates, hist, soil_hist, rain14, soil_now = await catchment_raw(c)
    return compute_risk(c, dates, hist, soil_hist, rain14, soil_now)


@app.get("/advisory/{catchment_id}")
async def advisory(catchment_id: str):
    c = get_catchment(catchment_id)
    if c is None: raise HTTPException(status_code=404, detail="unknown catchment")
    dates, hist, soil_hist, rain14, soil_now = await catchment_raw(c)
    risk = compute_risk(c, dates, hist, soil_hist, rain14, soil_now)
    return build_advisory(c, risk)


# --- Farmer Registry ---
@app.post("/farmers", status_code=201)
def create_farmer(payload: FarmerCreate):
    if get_catchment(payload.catchment_id) is None:
        raise HTTPException(status_code=404, detail="unknown catchment")
    if payload.language not in ("en", "ny"):
        raise HTTPException(status_code=422, detail="language must be 'en' or 'ny'")
    phone = normalize_phone(payload.phone)
    if not valid_phone(phone):
        raise HTTPException(status_code=422, detail="invalid Malawian phone number")

    db = SessionLocal()
    try:
        farmer = db.query(Farmer).filter(Farmer.phone == phone).first()
        if farmer:
            farmer.name = payload.name or farmer.name
            farmer.language = payload.language
            farmer.catchment_id = payload.catchment_id
            farmer.crops = payload.crops or farmer.crops
            farmer.active = True
        else:
            farmer = Farmer(phone=phone, name=payload.name, language=payload.language,
                            catchment_id=payload.catchment_id, crops=payload.crops)
            db.add(farmer)
        db.commit();
        db.refresh(farmer)
        return _out(farmer)
    finally:
        db.close()


@app.get("/farmers")
def list_farmers(catchment_id: str | None = None, active_only: bool = True):
    db = SessionLocal()
    try:
        q = db.query(Farmer)
        if catchment_id: q = q.filter(Farmer.catchment_id == catchment_id)
        if active_only: q = q.filter(Farmer.active.is_(True))
        return {"count": len(q.all()), "farmers": [_out(f) for f in q.all()]}
    finally:
        db.close()


@app.delete("/farmers/{farmer_id}")
def deactivate_farmer(farmer_id: int):
    db = SessionLocal()
    try:
        farmer = db.get(Farmer, farmer_id)
        if farmer is None: raise HTTPException(status_code=404, detail="farmer not found")
        farmer.active = False;
        db.commit()
        return {"status": "deactivated", "id": farmer_id}
    finally:
        db.close()


# --- Delivery ---
@app.post("/alerts/test")
async def alert_test(payload: AlertTest):
    c = get_catchment(payload.catchment_id)
    if c is None: raise HTTPException(status_code=404, detail="unknown catchment")
    if payload.language not in ("en", "ny"): raise HTTPException(status_code=422,
                                                                 detail="language must be 'en' or 'ny'")
    phone = normalize_phone(payload.phone)
    if not valid_phone(phone): raise HTTPException(status_code=422, detail="invalid Malawian phone number")

    dates, hist, soil_hist, rain14, soil_now = await catchment_raw(c)
    risk = compute_risk(c, dates, hist, soil_hist, rain14, soil_now)
    adv = build_advisory(c, risk)
    return send_sms(phone, adv["sms"][payload.language])


# --- USSD Callback ---
@app.post("/ussd")
async def ussd_callback(
        sessionId: str = Form(...), phoneNumber: str = Form(...),
        serviceCode: str = Form(...), text: str = Form("")
):
    reply = await handle_ussd(phoneNumber, text)
    return Response(content=reply, media_type="text/plain")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)