import numpy as np

# Color mapping for UI
COLOR = {
    "low": "green",
    "moderate": "yellow",
    "high": "orange",
    "severe": "red"
}

LEVELS_ORDER = ["low", "moderate", "high", "severe"]


def _get_level(score):
    """Converts a 0-100 score into a risk level."""
    if score >= 80: return "severe"
    if score >= 60: return "high"
    if score >= 40: return "moderate"
    return "low"


def _safe_percentile(data_array, value):
    """
    Safely calculates what percentile 'value' is within 'data_array'.
    Fixes the 'truth value of an array is ambiguous' NumPy error.
    """
    # 1. Check if array is empty or None
    if data_array is None or len(data_array) == 0:
        return 50.0  # Default to median if no historical data exists

    # 2. Clean NaN values from NumPy array
    clean_data = data_array[~np.isnan(data_array)]
    if len(clean_data) == 0:
        return 50.0

    # 3. Calculate percentile
    percentile = float(np.sum(clean_data < value) / len(clean_data) * 100)
    return max(0.0, min(100.0, percentile))  # Clamp between 0 and 100


def compute_risk(c, dates, hist, soil_hist, rain14, soil_now):
    """
    Main engine function. Computes risk scores for 7d and 14d horizons.
    """
    # --- 1. Calculate Drivers ---
    rain_7d_mm = float(np.nansum(rain14[:7]))
    rain_14d_mm = float(np.nansum(rain14))

    # Average daily rain for percentile comparison against historical daily data
    avg_rain_7d = rain_7d_mm / 7.0 if rain_7d_mm > 0 else 0.0
    avg_rain_14d = rain_14d_mm / 14.0 if rain_14d_mm > 0 else 0.0

    # Percentiles using the safe helper
    rain_7d_pct = _safe_percentile(hist, avg_rain_7d)
    rain_14d_pct = _safe_percentile(hist, avg_rain_14d)
    soil_pct = _safe_percentile(soil_hist, soil_now)

    # Simple projection for soil moisture in 14 days
    soil_projected_14d = min(0.8, soil_now + (rain_14d_mm / 200.0))
    soil_proj_pct = _safe_percentile(soil_hist, soil_projected_14d)

    # --- 2. Calculate Scores (0-100) ---
    # River flood is more sensitive to intense short-term rain (7d)
    score_river_7d = (rain_7d_pct * 0.7) + (soil_pct * 0.3)
    score_river_14d = (rain_14d_pct * 0.6) + (soil_pct * 0.4)

    # Waterlogging is more sensitive to sustained saturation and soil state
    score_water_7d = (rain_7d_pct * 0.4) + (soil_pct * 0.6)
    score_water_14d = (rain_14d_pct * 0.3) + (soil_pct * 0.7)

    # --- 3. Build Horizon Objects ---
    def make_horizon(r_score, w_score):
        r_level = _get_level(r_score)
        w_level = _get_level(w_score)

        # Overall for this horizon is the worst of the two
        overall_level = max([r_level, w_level], key=lambda x: LEVELS_ORDER.index(x))

        return {
            "river_flood": {"score": round(r_score, 1), "level": r_level, "color": COLOR[r_level]},
            "waterlogging": {"score": round(w_score, 1), "level": w_level, "color": COLOR[w_level]}
        }, overall_level, COLOR[overall_level]

    h7d, ol7d, oc7d = make_horizon(score_river_7d, score_water_7d)
    h14d, ol14d, oc14d = make_horizon(score_river_14d, score_water_14d)

    # Final overall across both horizons
    overall_level = max([ol7d, ol14d], key=lambda x: LEVELS_ORDER.index(x))
    overall_color = COLOR[overall_level]

    # --- 4. Return JSON Structure ---
    return {
        "horizon_7d": h7d,
        "horizon_14d": h14d,
        "overall_level": overall_level,
        "overall_color": overall_color,
        "drivers": {
            "rain_7d_mm": round(rain_7d_mm, 1),
            "rain_7d_percentile": round(rain_7d_pct, 1),
            "rain_14d_percentile": round(rain_14d_pct, 1),
            "antecedent_30d_percentile": 50.0,  # Placeholder
            "soil_now_m3m3": round(float(soil_now), 3),
            "soil_percentile": round(soil_pct, 1),
            "soil_percentile_projected_14d": round(soil_proj_pct, 1),
            "baseline_month": 12
        }
    }