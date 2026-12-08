import time
import httpx
import numpy as np

_TTL_SECONDS = 3600
_raw_cache = {}


def _get_safe_mock_data():
    n_days = 3650
    dates = [f"2016-01-{(i % 28) + 1:02d}" for i in range(n_days)]
    hist_rain = np.zeros(n_days)
    for i in range(0, n_days, 15): hist_rain[i] = 12.5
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
        # Return 6 values: data + False (meaning LIVE data)
        return result + (False,)
    except Exception as e:
        print(f"[FALLBACK] API failed for {key}: {e}. Serving mock data.")
        mock = _get_safe_mock_data()
        # Return 6 values: mock data + True (meaning MOCK data)
        return mock + (True,)


async def _catchment_raw_uncached(c):
    lat, lon = c["lat"], c["lon"]
    # Simplified for stability - using forecast only for now to avoid archive 429s
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat, "longitude": lon,
        "daily": "precipitation_sum", "hourly": "soil_moisture_9_to_27cm",
        "forecast_days": 14, "timezone": "UTC"
    }
    async with httpx.AsyncClient() as client:
        r = await client.get(url, params=params, timeout=10.0)
        r.raise_for_status()
        data = r.json()

    daily = data.get("daily", {})
    hourly = data.get("hourly", {})

    dates = daily.get("time", [])
    hist_rain = np.array(daily.get("precipitation_sum", [0] * 14),
                         dtype=float)  # Using 14d as proxy for history in this fix
    soil_hist = np.array(hourly.get("soil_moisture_9_to_27cm", [0.3] * 336), dtype=float)

    rain14 = np.array(daily.get("precipitation_sum", [0] * 14), dtype=float)
    soil_now = float(hourly.get("soil_moisture_9_to_27cm", [0.3])[0])

    return dates, hist_rain, soil_hist, rain14, soil_now