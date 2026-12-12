import os
import json
import httpx
import numpy as np
import psycopg
from pathlib import Path
import datetime

# 1. Load catchments
catchments_file = Path(__file__).parent.parent / "app" / "catchments.json"
with open(catchments_file, "r") as f:
    data = json.load(f)
    CATCHMENTS = data["catchments"]

DATABASE_URL = os.environ["DATABASE_URL"]


def fetch(lat, lon):
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat, "longitude": lon,
        "daily": "precipitation_sum",
        "hourly": "soil_moisture_7_to_28cm",
        "past_days": 14, "forecast_days": 14, "timezone": "UTC",
    }
    r = httpx.get(url, params=params, timeout=20.0)
    r.raise_for_status()
    return r.json()


def compute(daily, hourly):
    # --- PAST RAIN (Last 7 days) ---
    rain14 = np.array(daily.get("precipitation_sum", [0] * 14), dtype=float)
    rain7 = float(rain14[:7].sum())

    # --- FUTURE RAIN (Next 3 days) ---
    # Find today's index in the time array to safely slice the next 3 days
    today_str = datetime.date.today().isoformat()
    times = daily.get("time", [])
    forecast_rain_3d = 0.0
    try:
        today_idx = times.index(today_str)
        # Sum the precipitation for the 3 days AFTER today
        forecast_rain_3d = sum(
            float(x) for x in daily.get("precipitation_sum", [0] * len(times))[today_idx + 1:today_idx + 4])
    except ValueError:
        pass  # Default to 0 if date not found

    # --- SOIL & SCORE ---
    soil = np.array(hourly.get("soil_moisture_7_to_28cm", [0.3] * 336), dtype=float)
    rain7_pct = float((rain14 < rain7 / 7).sum()) / len(rain14) * 100 if len(rain14) else 50.0
    soil_now = float(soil[-1]) if len(soil) and not np.isnan(soil[-1]) else 0.3
    score = rain7_pct * 0.7 + 50 * 0.3
    level = "high" if score >= 80 else "moderate" if score >= 40 else "low"

    return {
        "score": round(score, 1), "level": level,
        "rain7": round(rain7, 1), "soil": round(soil_now, 3),
        "forecast_rain_3d": round(forecast_rain_3d, 1)  # Return the new value
    }


print(f"🚀 Starting refresh for {len(CATCHMENTS)} catchments...")

with psycopg.connect(DATABASE_URL) as conn:
    cur = conn.cursor()

    # Create table AND add the new column if it doesn't exist
    cur.execute("""
        CREATE TABLE IF NOT EXISTS risk_cache (
            catchment_id TEXT PRIMARY KEY,
            score REAL, level TEXT, rain7 REAL, soil REAL,
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    cur.execute("ALTER TABLE risk_cache ADD COLUMN IF NOT EXISTS forecast_rain_3d REAL;")

    for c in CATCHMENTS:
        try:
            data = fetch(c["lat"], c["lon"])
            risk = compute(data["daily"], data["hourly"])

            # Update INSERT to include the new forecast column
            cur.execute("""
                INSERT INTO risk_cache (catchment_id, score, level, rain7, soil, forecast_rain_3d, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, NOW())
                ON CONFLICT (catchment_id) DO UPDATE SET
                    score=EXCLUDED.score, level=EXCLUDED.level,
                    rain7=EXCLUDED.rain7, soil=EXCLUDED.soil,
                    forecast_rain_3d=EXCLUDED.forecast_rain_3d,
                    updated_at=NOW()
            """, (c["id"], risk["score"], risk["level"], risk["rain7"], risk["soil"], risk["forecast_rain_3d"]))
            print(f"✓ {c['id']}: {risk['level']} (Forecast: {risk['forecast_rain_3d']}mm)")
        except Exception as e:
            print(f"✗ {c['id']}: Failed - {e}")

    conn.commit()
    print("✅ Database updated successfully!")