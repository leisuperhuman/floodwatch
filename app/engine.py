import numpy as np

COLOR = {"low": "green", "moderate": "yellow", "high": "orange", "severe": "red", "unknown": "grey"}


def _get_level(score):
    if score >= 80: return "severe"
    if score >= 60: return "high"
    if score >= 40: return "moderate"
    return "low"


def _safe_percentile(data_array, value):
    if data_array is None or len(data_array) == 0: return 50.0
    clean_data = data_array[~np.isnan(data_array)]
    if len(clean_data) == 0: return 50.0
    percentile = float(np.sum(clean_data < value) / len(clean_data) * 100)
    return max(0.0, min(100.0, percentile))


def compute_risk(c, dates, hist, soil_hist, rain14, soil_now, is_mock_data=False):
    if is_mock_data:
        return {
            "horizon_7d": {"river_flood": {"score": 0.0, "level": "unknown", "color": "grey"},
                           "waterlogging": {"score": 0.0, "level": "unknown", "color": "grey"}},
            "horizon_14d": {"river_flood": {"score": 0.0, "level": "unknown", "color": "grey"},
                            "waterlogging": {"score": 0.0, "level": "unknown", "color": "grey"}},
            "overall_level": "unknown", "overall_color": "grey",
            "drivers": {"rain_7d_mm": 0.0, "soil_now_m3m3": 0.0},
            "data_status": "fallback"
        }

    rain_7d_mm = float(np.nansum(rain14[:7]))
    rain_14d_mm = float(np.nansum(rain14))
    avg_rain_7d = rain_7d_mm / 7.0 if rain_7d_mm > 0 else 0.0
    avg_rain_14d = rain_14d_mm / 14.0 if rain_14d_mm > 0 else 0.0

    rain_7d_pct = _safe_percentile(hist, avg_rain_7d)
    rain_14d_pct = _safe_percentile(hist, avg_rain_14d)
    soil_pct = _safe_percentile(soil_hist, soil_now)

    score_river_7d = (rain_7d_pct * 0.7) + (soil_pct * 0.3)
    score_water_7d = (rain_7d_pct * 0.4) + (soil_pct * 0.6)

    r_level = _get_level(score_river_7d)
    w_level = _get_level(score_water_7d)

    return {
        "horizon_7d": {"river_flood": {"score": round(score_river_7d, 1), "level": r_level, "color": COLOR[r_level]},
                       "waterlogging": {"score": round(score_water_7d, 1), "level": w_level, "color": COLOR[w_level]}},
        "overall_level": "low", "overall_color": "green",
        "drivers": {"rain_7d_mm": round(rain_7d_mm, 1), "soil_now_m3m3": round(float(soil_now), 3)},
        "data_status": "live"
    }