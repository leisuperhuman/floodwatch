import os
import httpx
import numpy as np
import psycopg

DATABASE_URL = os.environ["DATABASE_URL"]

CATCHMENTS = [
    {"id": "zomba_plain", "lat": -15.38, "lon": 28.0},
    {"id": "dowa_plains", "lat": -13.7, "lon": 33.9},
    {"id": "lilongwe_west", "lat": -13.98, "lon": 33.7},
]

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
    rain14 = np.array(daily.get("precipitation_sum", [0]*14), dtype=float)
    soil = np.array(hourly.get("soil_moisture_7_to_28cm", [0.3]*336), dtype=float)
    rain7 = float(rain14[:7].sum())
    rain7_pct = float((rain14 < rain7/7).sum()) / len(rain14) * 100 if len(rain14) else 50.0
    soil_now = float(soil[-1]) if len(soil) and not np.isnan(soil[-1]) else 0.3
    score = rain7_pct * 0.7 + 50 * 0.3
    level = "high" if score >= 80 else "moderate" if score >= 40 else "low"
    return {"score": round(score,1), "level": level, "rain7": round(rain7,1), "soil": round(soil_now,3)}

with psycopg.connect(DATABASE_URL) as conn:
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS risk_cache (
            catchment_id TEXT PRIMARY KEY,
            score REAL, level TEXT, rain7 REAL, soil REAL,
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    for c in CATCHMENTS:
        data = fetch(c["lat"], c["lon"])
        risk = compute(data["daily"], data["hourly"])
        cur.execute("""
            INSERT INTO risk_cache (catchment_id, score, level, rain7, soil, updated_at)
            VALUES (%s, %s, %s, %s, %s, NOW())
            ON CONFLICT (catchment_id) DO UPDATE SET
                score=EXCLUDED.score, level=EXCLUDED.level,
                rain7=EXCLUDED.rain7, soil=EXCLUDED.soil,
                updated_at=NOW()
        """, (c["id"], risk["score"], risk["level"], risk["rain7"], risk["soil"]))
        print(f"✓ {c['id']}: {risk}")
    conn.commit()