import time
import httpx
import numpy as np
from datetime import datetime, timedelta, timezone

# --- Caching Configuration ---
_TTL_SECONDS = 3600  # Cache live data for 1 hour
_raw_cache = {}  # Stores (timestamp, result_tuple) per catchment


def _get_mock_data():
    """Returns safe, default data if the weather API is blocked or down."""
    # 10 years of daily dates (approx 3650 days)
    dates = [f"2016-01-{(i % 28) + 1:02d}" for i in range(3650)]
    hist_rain = np.zeros(3650)  # 0mm rain historically
    soil_hist = np.full(3650 * 24, 0.3)  # Normal soil moisture
    rain14 = np.zeros(14)  # 0mm rain in forecast
    soil_now = 0.3  # Normal current soil
    return dates, hist_rain, soil_hist, rain14, soil_now


async def catchment_raw(c):
    """Cached wrapper around the live fetcher."""
    key = c.get("id") or c.get("name_en")
    now = time.time()
    entry = _raw_cache.get(key)

    # 1. Fresh cache hit -> return it immediately
    if entry and (now - entry[0]) < _TTL_SECONDS:
        return entry[1]

    # 2. Cache miss or stale -> fetch live data
    try:
        result = await _catchment_raw_uncached(c)
        _raw_cache[key] = (now, result)
        return result
    except Exception as e:
        # 3. API failed (429, 500, timeout) -> serve safe mock data
        print(f"[FALLBACK] API failed for {key}: {e}. Serving mock data.")
        mock = _get_mock_data()
        _raw_cache[key] = (now, mock)  # Cache the mock so we don't keep trying
        return mock


async def _catchment_raw_uncached(c):
    """The original live data fetcher."""
    lat, lon = c["lat"], c["lon"]

    # Fetch both datasets
    archive_data = await fetch_archive(lat, lon)
    forecast_data = await fetch_forecast(lat, lon)

    # 1. Process Historical Archive
    daily = archive_data.get("daily", {})
    hourly = archive_data.get("hourly", {})

    dates = daily.get("time", [])
    hist_rain = np.array(daily.get("precipitation_sum", [0] * len(dates)), dtype=float)
    hist_rain = np.nan_to_num(hist_rain, nan=0.0)

    soil_hist = np.array(hourly.get("soil_moisture_7_to_28cm_mean", [0] * len(dates) * 24), dtype=float)
    soil_hist = np.nan_to_num(soil_hist, nan=0.3)

    # 2. Process 14-Day Forecast
    f_daily = forecast_data.get("daily", {})
    f_hourly = forecast_data.get("hourly", {})

    rain14 = np.array(f_daily.get("precipitation_sum", [0] * 14), dtype=float)
    rain14 = np.nan_to_num(rain14, nan=0.0)

    soil_now_list = f_hourly.get("soil_moisture_9_to_27cm", [0.3])
    soil_now = float(soil_now_list[0]) if soil_now_list else 0.3
    if np.isnan(soil_now): soil_now = 0.3

    return dates, hist_rain, soil_hist, rain14, soil_now


async def fetch_archive(lat, lon):
    """Fetches 10-year historical data from Open-Meteo Archive API."""
    url = "https://archive-api.open-meteo.com/v1/archive"
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": "2016-01-01",
        "end_date": "2026-12-07",
        "daily": "precipitation_sum",
        "hourly": "soil_moisture_7_to_28cm_mean",
        "timezone": "UTC"
    }
    async with httpx.AsyncClient() as client:
        r = await client.get(url, params=params, timeout=15.0)
        r.raise_for_status()  # This throws the 429 error if blocked
        return r.json()


async def fetch_forecast(lat, lon):
    """Fetches 14-day forecast from Open-Meteo Forecast API."""
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": "precipitation_sum",
        "hourly": "soil_moisture_9_to_27cm",
        "forecast_days": 14,
        "timezone": "UTC"
    }
    async with httpx.AsyncClient() as client:
        r = await client.get(url, params=params, timeout=15.0)
        r.raise_for_status()
        return r.json()


async def catchment_data(c):
    """Returns raw JSON data for the /data/{id} endpoint."""
    lat, lon = c["lat"], c["lon"]
    archive = await fetch_archive(lat, lon)
    forecast = await fetch_forecast(lat, lon)
    return {"archive": archive, "forecast": forecast}