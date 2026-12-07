import asyncio

import folium
import streamlit as st
from streamlit_folium import st_folium

from app.config import CATCHMENTS
from app.ingestion import catchment_raw
from app.engine import compute_risk, COLOR
from app.advisory import build_advisory

st.set_page_config(page_title="Flood Watch — AEDO Dashboard", layout="wide")

HEX = {"green": "#22c55e", "yellow": "#eab308", "orange": "#f97316", "red": "#ef4444"}
LABEL = {"low": "🟢 Low", "moderate": "🟡 Moderate",
         "high": "🟠 High", "severe": "🔴 Severe"}


@st.cache_data(ttl=3600, show_spinner="Fetching live hydrological data...")
def load_all():
    """Compute risk + advisory for every pilot catchment (cached 1 hour)."""
    out = []
    for c in CATCHMENTS:
        dates, hist, soil_hist, rain14, soil_now = asyncio.run(
            catchment_raw(c))
        risk = compute_risk(c, dates, hist, soil_hist, rain14, soil_now)
        adv = build_advisory(c, risk)
        out.append((c, risk, adv))
    return out


st.title("🌊 Flood Watch — AEDO Operations Dashboard")
st.caption("Live multi-layer hydrological risk for Malawi pilot catchments · "
           "Updated daily · Sources: Open-Meteo / ERA5")

if st.sidebar.button("🔄 Refresh data"):
    st.cache_data.clear()

data = load_all()

# --- Header stats ---
alerts = [x for x in data if x[1]["overall_level"] in ("high", "severe")]
c1, c2, c3 = st.columns(3)
c1.metric("Catchments monitored", len(data))
c2.metric("Areas at HIGH+ risk", len(alerts))
c3.metric("Registered farmers", "see /farmers")

# --- Map ---
st.subheader("Risk Map")
# Use OpenStreetMap tiles (free, no API key required)
m = folium.Map(location=[-14.0, 34.0], zoom_start=6, tiles="OpenStreetMap")
for c, risk, adv in data:
    color = HEX[risk["overall_color"]]
    popup = (
        f"<b>{c['name_en']}</b><br>"
        f"Overall: <b>{LABEL[risk['overall_level']]}</b><br>"
        f"7d — River: {risk['horizon_7d']['river_flood']['score']} "
        f"({risk['horizon_7d']['river_flood']['level']})<br>"
        f"7d — Waterlogging: {risk['horizon_7d']['waterlogging']['score']} "
        f"({risk['horizon_7d']['waterlogging']['level']})<br>"
        f"14d — River: {risk['horizon_14d']['river_flood']['score']}<br>"
        f"14d — Waterlogging: {risk['horizon_14d']['waterlogging']['score']}<br>"
        f"Rain 7d: {risk['drivers']['rain_7d_mm']} mm "
        f"(pct {risk['drivers']['rain_7d_percentile']})"
    )
    folium.CircleMarker(
        location=[c["lat"], c["lon"]], radius=16,
        color=color, fill=True, fill_color=color, fill_opacity=0.75,
        popup=folium.Popup(popup, max_width=320),
    ).add_to(m)
st_folium(m, width=720, height=480)

# --- Table ---
st.subheader("Detailed Scores")
rows = []
for c, risk, adv in data:
    rows.append({
        "Catchment": c["name_en"],
        "Overall": LABEL[risk["overall_level"]],
        "River 7d": risk["horizon_7d"]["river_flood"]["score"],
        "Water 7d": risk["horizon_7d"]["waterlogging"]["score"],
        "River 14d": risk["horizon_14d"]["river_flood"]["score"],
        "Water 14d": risk["horizon_14d"]["waterlogging"]["score"],
        "Rain 7d (mm)": risk["drivers"]["rain_7d_mm"],
        "Rain pct": risk["drivers"]["rain_7d_percentile"],
        "Soil pct": risk["drivers"]["soil_percentile"],
        "Alerts?": "YES" if adv["active_hazards_7d"] or adv["prep_hazards_14d"] else "no",
    })
st.dataframe(rows, width='stretch')

# --- Per-catchment advisory preview ---
st.subheader("Outbound Alert Preview")
names = [c["name_en"] for c, _, _ in data]
sel = st.selectbox("Select catchment", names)
idx = names.index(sel)
_, _, adv = data[idx]
st.write("**Chichewa SMS:**", adv["sms"]["ny"])
st.write("**English SMS:**", adv["sms"]["en"])
st.write("Active hazards (7d):", adv["active_hazards_7d"] or "none")
st.write("Prep hazards (14d):", adv["prep_hazards_14d"] or "none")