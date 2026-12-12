import os
import json
from pathlib import Path
from fastapi import FastAPI
import psycopg

app = FastAPI()
DATABASE_URL = os.environ.get("DATABASE_URL")

@app.get("/health")
def health_check():
    return {"status": "ok", "service": "floodwatch-engine"}

@app.get("/catchments")
def get_catchments():
    try:
        catchments_file = Path(__file__).parent / "catchments.json"
        with open(catchments_file, "r") as f:
            data = json.load(f)
        return data["catchments"]
    except Exception as e:
        return {"error": str(e)}

@app.get("/risk/{catchment_id}")
def get_risk(catchment_id: str):
    try:
        with psycopg.connect(DATABASE_URL) as conn:
            cur = conn.cursor()
            # UPDATED: Fetching forecast_rain_14d
            cur.execute("""
                SELECT score, level, rain7, soil, forecast_rain_14d, updated_at
                FROM risk_cache
                WHERE catchment_id = %s
            """, (catchment_id,))
            row = cur.fetchone()

            if not row:
                return {"overall_level": "unknown", "data_status": "waiting_for_scheduler"}

            score, level, rain7, soil, forecast_rain, updated_at = row

            return {
                "overall_level": level,
                "overall_color": "green" if level == "low" else "orange" if level == "moderate" else "red",
                "drivers": {
                    "rain_7d_mm": rain7,
                    "soil_now_m3m3": soil,
                    "forecast_rain_14d": forecast_rain  # <-- NEW 14-DAY DATA
                },
                "data_status": "live_from_db",
                "updated_at": str(updated_at)
            }
    except Exception as e:
        return {"overall_level": "unknown", "data_status": "db_error", "error": str(e)}