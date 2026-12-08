import time
import httpx
import numpy as np
from datetime import datetime, timedelta, timezone

_TTL_SECONDS = 3600
_raw_cache = {}


def _get_safe_mock_data():
    """Returns realistic mock data to prevent math errors in the engine."""
    n_days = 3650
    dates = [f"2016-01-{(i % 28) + 1:02d}" for i in range(n_days)]

    hist_rain = np.zeros(n_days)
    for i in range(0, n_days, 15):
        hist_rain[i] = 12.5

    soil_hist = np.full(n_days * 24, 0.35)
    rain14 = np.zeros(14)
    rain14[0] = 5.0
    rain14[1] = 12.0
    soil_now = 0.45

    return dates, hist_rain, soil_hist, rain14, soil_now


async def catchment_raw(c):
    key = c.get("id") or c.get("name_en")
    now = time.time()
    entry = _raw_cache.get(key)

    if entry and (now - entry[0]) < _TTL_SECONDS:
        return entry[1]

    try:
        result = await _catchment_raw_uncached(c)
        # Add a flag: False means this is LIVE data
        result_with_flag = result + (False,)
        _raw_cache[key] = (now, result_with_flag)
        return result_with_flag
    except Exception as e:
        print(f"[FALLBACK] API failed for {key}: {e}. Serving safe mock data.")
        mock = _get_safe_mock_data()
        # Add a flag: True means this is MOCK/FALLBACK data
        mock_with_flag = mock + (True,)
        _raw_cache[key] = (now, mock_with_flag)
        return mock_with_flag


async def _catchment_raw_uncached(c):
    lat, lon = c["lat"], c["lon"]
    archive_data = await fetch_archive(lat, lon)
    forecast_data = await fetch_forecast(lat, lon)

    daily = archive_data.get("daily", {})
    hourly = archive_data.get("hourly", {})

    dates = daily.get("time", [])
    hist_rain = np.array(daily.get("precipitation_sum", [0] * len(dates)), dtype=float)
    hist_rain = np.nan_to_num(hist_rain, nan=0.0)

    soil_hist = np.array(hourly.get("soil_moisture_7_to_28cm_mean", [0] * len(dates) * 24), dtype=float)
    soil_hist = np.nan_to_num(soil_hist, nan=0.3)

    f_daily = forecast_data.get("daily", {})
    f_hourly = forecast_data.get("hourly", {})

    rain14 = np.array(f_daily.get("precipitation_sum", [0] * 14), dtype=float)
    rain14 = np.nan_to_num(rain14, nan=0.0)

    soil_now_list = f_hourly.get("soil_moisture_9_to_27cm", [0.3])
    soil_now = float(soil_now_list[0]) if soil_now_list else 0.3
    if np.isnan(soil_now): soil_now = 0.3

    return dates, hist_rain, soil_hist, rain14, soil_now


async def fetch_archive(lat, lon):
    url = "https://archive-api.open-meteo.com/v1/archive"
    params = {
        "latitude": lat, "longitude": lon,
        "start_date": "2016-01-01", "end_date": "2026-12-07",
        "daily": "precipitation_sum", "hourly": "soil_moisture_7_to_28cm_mean",
        "timezone": "UTC"
    }
    async with httpx.AsyncClient() as client:
        r = await client.get(url, params=params, timeout=15.0)
        r.raise_for_status()
        return r.json()


async def fetch_forecast(lat, lon):
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat, "longitude": lon,
        "daily": "precipitation_sum", "hourly": "soil_moisture_9_to_27cm",
        "forecast_days": 14, "timezone": "UTC"
    }
    async with httpx.AsyncClient() as client:
        r = await client.get(url, params=params, timeout=15.0)
        r.raise_for_status()
        return r.json()


async def catchment_data(c):
    lat, lon = c["lat"], c["lon"]
    archive = await fetch_archive(lat, lon)
    forecast = await fetch_forecast(lat, lon)
    return {"archive": archive, "forecast": forecast}