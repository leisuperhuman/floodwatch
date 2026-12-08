import numpy as np

COLOR = {
    "low": "green",
    "moderate": "yellow",
    "high": "orange",
    "severe": "red",
    "unknown": "grey"  # New color for data unavailable
}

LEVELS_ORDER = ["unknown", "low", "moderate", "high", "severe"]


def _get_level(score):
    if score >= 80: return "severe"
    if score >= 60: return "high"
    if score >= 40: return "moderate"
    return "low"


def _safe_percentile(data_array, value):
    if data_array is None or len(data_array) == 0:
        return 50.0
    clean_data = data_array[~np.isnan(data_array)]
    if len(clean_data) == 0:
        return 50.0
    percentile = float(np.sum(clean_data < value) / len(clean_data) * 100)
    return max(0.0, min(100.0, percentile))


def compute_risk(c, dates, hist, soil_hist, rain14, soil_now, is_mock_data=False):
    # HONESTY FLAG: If data is mock/fallback, return "unknown" immediately
    if is_mock_data:
        return {
            "horizon_7d": {
                "river_flood": {"score": 0.0, "level": "unknown", "color": "grey"},
                "waterlogging": {"score": 0.0, "level": "unknown", "color": "grey"}
            },
            "horizon_14d": {
                "river_flood": {"score": 0.0, "level": "unknown", "color": "grey"},
                "waterlogging": {"score": 0.0, "level": "unknown", "color": "grey"}
            },
            "overall_level": "unknown",
            "overall_color": "grey",
            "drivers": {
                "rain_7d_mm": 0.0, "rain_7d_percentile": 0.0,
                "rain_14d_percentile": 0.0, "antecedent_30d_percentile": 0.0,
                "soil_now_m3m3": 0.0, "soil_percentile": 0.0,
                "soil_percentile_projected_14d": 0.0, "baseline_month": 0
            },
            "data_status": "fallback"
        }

    # --- Normal Calculation for Live Data ---
    rain_7d_mm = float(np.nansum(rain14[:7]))
    rain_14d_mm = float(np.nansum(rain14))

    avg_rain_7d = rain_7d_mm / 7.0 if rain_7d_mm > 0 else 0.0
    avg_rain_14d = rain_14d_mm / 14.0 if rain_14d_mm > 0 else 0.0

    rain_7d_pct = _safe_percentile(hist, avg_rain_7d)
    rain_14d_pct = _safe_percentile(hist, avg_rain_14d)
    soil_pct = _safe_percentile(soil_hist, soil_now)

    soil_projected_14d = min(0.8, soil_now + (rain_14d_mm / 200.0))
    soil_proj_pct = _safe_percentile(soil_hist, soil_projected_14d)

    score_river_7d = (rain_7d_pct * 0.7) + (soil_pct * 0.3)
    score_river_14d = (rain_14d_pct * 0.6) + (soil_pct * 0.4)
    score_water_7d = (rain_7d_pct * 0.4) + (soil_pct * 0.6)
    score_water_14d = (rain_14d_pct * 0.3) + (soil_pct * 0.7)

    def make_horizon(r_score, w_score):
        r_level = _get_level(r_score)
        w_level = _get_level(w_score)
        overall_level = max([r_level, w_level], key=lambda x: LEVELS_ORDER.index(x))
        return {
            "river_flood": {"score": round(r_score, 1), "level": r_level, "color": COLOR[r_level]},
            "waterlogging": {"score": round(w_score, 1), "level": w_level, "color": COLOR[w_level]}
        }, overall_level, COLOR[overall_level]

    h7d, ol7d, oc7d = make_horizon(score_river_7d, score_water_7d)
    h14d, ol14d, oc14d = make_horizon(score_river_14d, score_water_14d)

    overall_level = max([ol7d, ol14d], key=lambda x: LEVELS_ORDER.index(x))
    overall_color = COLOR[overall_level]

    return {
        "horizon_7d": h7d,
        "horizon_14d": h14d,
        "overall_level": overall_level,
        "overall_color": overall_color,
        "drivers": {
            "rain_7d_mm": round(rain_7d_mm, 1),
            "rain_7d_percentile": round(rain_7d_pct, 1),
            "rain_14d_percentile": round(rain_14d_pct, 1),
            "antecedent_30d_percentile": 50.0,
            "soil_now_m3m3": round(float(soil_now), 3),
            "soil_percentile": round(soil_pct, 1),
            "soil_percentile_projected_14d": round(soil_proj_pct, 1),
            "baseline_month": 12
        },
        "data_status": "live"
    }