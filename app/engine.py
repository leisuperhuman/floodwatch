import datetime as dt

import numpy as np


def rolling_sums(daily, days):
    """All historical totals for windows of `days`."""
    a = np.asarray(daily, dtype=float)
    c = np.cumsum(np.insert(a, 0, 0.0))
    return c[days:] - c[:-days]


def rolling_sums_month(dates, daily, days, month):
    """Baseline windows ending in the same calendar month (seasonal fairness).
    Falls back to all-season if fewer than 30 matching windows."""
    sums = rolling_sums(daily, days)
    end_dates = dates[days - 1: days - 1 + len(sums)]
    mask = np.array([int(d[5:7]) == month for d in end_dates])
    filtered = sums[mask]
    return filtered if len(filtered) >= 30 else sums


def pct_rank(series, value):
    """Percentile of `value` against a historical distribution."""
    s = np.asarray(series, dtype=float)
    if len(s) == 0:
        return 50.0
    return float((s < value).mean() * 100.0)


def soil_percentile(dates, soil_hist, soil_now, month):
    """Today's root-zone wetness ranked against this catchment's OWN history
    for the same month. Normalizes away soil-texture differences."""
    if soil_now is None or not soil_hist:
        return 50.0
    vals = [v for d, v in zip(dates, soil_hist)
            if v is not None and int(d[5:7]) == month]
    if len(vals) < 30:
        vals = [v for v in soil_hist if v is not None]
    if not vals:
        return 50.0
    return pct_rank(vals, soil_now)


def level(score):
    if score < 40:
        return "low"
    if score < 60:
        return "moderate"
    if score < 80:
        return "high"
    return "severe"


COLOR = {"low": "green", "moderate": "yellow", "high": "orange", "severe": "red"}


def compute_risk(c, dates, hist, soil_hist, rain14, soil_now):
    """Multi-layer hydrological risk (v0.6.0):
    impact-based weighting + horizon-aware soil wetting trajectory."""
    month = dt.date.today().month

    fc7 = sum(rain14[:7])
    fc14 = sum(rain14)
    api30 = sum(hist[-30:])                      # antecedent catchment wetness

    fc7_pct = pct_rank(rolling_sums_month(dates, hist, 7, month), fc7)
    fc14_pct = pct_rank(rolling_sums_month(dates, hist, 14, month), fc14)
    api30_pct = pct_rank(rolling_sums_month(dates, hist, 30, month), api30)

    ss_now = soil_percentile(dates, soil_hist, soil_now, month)
    # Wetting trajectory: by day 14 the forecast rain has rewet the profile.
    ss_14 = max(ss_now, 0.5 * ss_now + 0.5 * fc14_pct)

    low = c.get("lowland", 0.5) * 100            # topography: waterlogging exposure
    riv = c.get("river", 0.5) * 100              # topography: river-flood exposure

    def scores(fc_pct, ss):
        river = 0.50 * fc_pct + 0.15 * api30_pct + 0.10 * ss + 0.25 * riv
        water = 0.45 * fc_pct + 0.15 * api30_pct + 0.20 * ss + 0.20 * low
        return round(river, 1), round(water, 1)

    r7, w7 = scores(fc7_pct, ss_now)             # dry soil buffers the first week
    r14, w14 = scores(fc14_pct, ss_14)           # saturation returns by week 2

    def block(r, w):
        return {
            "river_flood": {"score": r, "level": level(r), "color": COLOR[level(r)]},
            "waterlogging": {"score": w, "level": level(w), "color": COLOR[level(w)]},
        }

    overall = level(max(r7, w7, r14, w14))
    return {
        "catchment_id": c["id"],
        "horizon_7d": block(r7, w7),
        "horizon_14d": block(r14, w14),
        "overall_level": overall,
        "overall_color": COLOR[overall],
        "drivers": {
            "rain_7d_mm": round(fc7, 1),
            "rain_7d_percentile": round(fc7_pct, 1),
            "rain_14d_percentile": round(fc14_pct, 1),
            "antecedent_30d_percentile": round(api30_pct, 1),
            "soil_now_m3m3": soil_now,
            "soil_percentile": round(ss_now, 1),
            "soil_percentile_projected_14d": round(ss_14, 1),
            "baseline_month": month,
        },
    }