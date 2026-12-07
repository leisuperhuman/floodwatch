import datetime as dt

import httpx
import numpy as np

ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
FORECAST = "https://api.open-meteo.com/v1/forecast"


def _clean(values):
    return [0.0 if v is None else float(v) for v in values]


def _last_valid(values):
    return next((v for v in reversed(values) if v is not None), None)


async def fetch_history(lat: float, lon: float):
    """~10 years of daily rainfall AND root-zone soil moisture (same ERA5 layer).
    Returns (dates, rain_mm, soil_m3m3)."""
    end = dt.date.today() - dt.timedelta(days=5)
    start = dt.date(2016, 1, 1)
    params = dict(
        latitude=lat,
        longitude=lon,
        start_date=start.isoformat(),
        end_date=end.isoformat(),
        daily="precipitation_sum,soil_moisture_7_to_28cm_mean",
        timezone="UTC",
    )
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.get(ARCHIVE, params=params)
        r.raise_for_status()
        daily = r.json()["daily"]

    rain = _clean(daily["precipitation_sum"])
    soil_raw = daily.get("soil_moisture_7_to_28cm_mean") or []
    soil = [None if v is None else float(v) for v in soil_raw]
    if len(soil) != len(rain):                      # defensive: align lengths
        soil = [None] * len(rain)
    return daily["time"], rain, soil


async def fetch_forecast(lat: float, lon: float):
    """14-day daily rain forecast + root-zone soil moisture series."""
    params = dict(
        latitude=lat,
        longitude=lon,
        daily="precipitation_sum",
        hourly="soil_moisture_9_to_27cm",
        forecast_days=14,
        timezone="UTC",
    )
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.get(FORECAST, params=params)
        r.raise_for_status()
        j = r.json()
    rain = _clean(j["daily"]["precipitation_sum"])
    soil = [v for v in j["hourly"]["soil_moisture_9_to_27cm"] if v is not None]
    return rain, soil


async def catchment_raw(c: dict):
    """Raw layers for the engine: (dates, hist, soil_hist, rain14, soil_now).
    soil_now = latest archive value (same layer as history => comparable)."""
    dates, hist, soil_hist = await fetch_history(c["lat"], c["lon"])
    rain14, soil_fc = await fetch_forecast(c["lat"], c["lon"])
    soil_now = _last_valid(soil_hist)
    if soil_now is None and soil_fc:
        soil_now = soil_fc[0]
    return dates, hist, soil_hist, rain14, soil_now


async def catchment_data(c: dict) -> dict:
    """Raw-data summary for the /data endpoint."""
    dates, hist, soil_hist = await fetch_history(c["lat"], c["lon"])
    rain14, soil = await fetch_forecast(c["lat"], c["lon"])
    years = len(hist) / 365.25
    soil_now = _last_valid(soil_hist)
    return {
        "catchment": c,
        "history": {
            "days": len(hist),
            "years": round(years, 1),
            "mean_annual_mm": round(sum(hist) / years, 1) if years else None,
        },
        "forecast": {
            "rain_7d_mm": round(sum(rain14[:7]), 1),
            "rain_14d_mm": round(sum(rain14), 1),
            "daily_mm": rain14,
        },
        "soil": {
            "now_m3m3": round(soil_now, 4) if soil_now is not None else None,
            "mean_7d_m3m3": round(float(np.mean(soil[:168])), 4) if len(soil) >= 168 else None,
        },
    }