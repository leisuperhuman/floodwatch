import streamlit as st
import requests
import folium
from streamlit_folium import st_folium

# --- CONFIGURATION ---
API_URL = "https://floodwatch-wnnd.onrender.com"
st.set_page_config(page_title="Flood Watch AEDO Dashboard", layout="wide", page_icon="🌊")

# --- STYLING ---
st.markdown("""
    <style>
    .big-font { font-size:20px !important; font-weight: bold; }
    .risk-low { color: green; }
    .risk-moderate { color: orange; }
    .risk-high { color: darkorange; }
    .risk-severe { color: red; }
    .risk-unknown { color: grey; }
    </style>
""", unsafe_allow_html=True)


# --- DATA FETCHING ---
# CHANGE: ttl=60 means it checks for new data every 60 seconds
@st.cache_data(ttl=60)
def get_catchments():
    try:
        res = requests.get(f"{API_URL}/catchments", timeout=10)
        res.raise_for_status()
        return res.json()
    except Exception as e:
        st.error(f"Failed to connect to API: {e}")
        return []


@st.cache_data(ttl=60)  # CHANGE: Check for new risk data every 60 seconds
def get_risk(catchment_id):
    try:
        # We add a random number to the URL to force Streamlit to bypass its own cache if needed
        res = requests.get(f"{API_URL}/risk/{catchment_id}?t={__import__('time').time()}", timeout=30)
        res.raise_for_status()
        return res.json()
    except Exception as e:
        return {"error": str(e)}


# --- MAIN APP ---
st.title("🌊 Flood Watch: AEDO Dashboard")
st.markdown("Live hydrological risk monitoring for Malawi pilot catchments.")

catchments = get_catchments()

if not catchments:
    st.stop()

# Sidebar for selection
st.sidebar.header("Catchment Selection")
selected_id = st.sidebar.selectbox(
    "Select a Catchment",
    [c['id'] for c in catchments],
    format_func=lambda x: next((c['name'] for c in catchments if c['id'] == x), x)
)

if selected_id:
    with st.spinner("Fetching live risk data..."):
        risk = get_risk(selected_id)

    if "error" in risk:
        st.error(f"Error fetching risk data: {risk['error']}")
    else:
        # Extract data
        overall_level = risk.get("overall_level", "unknown").upper()
        overall_color = risk.get("overall_color", "grey")
        drivers = risk.get("drivers", {})
        h7d = risk.get("horizon_7d", {})

        # Map the selected catchment
        selected_c = next((c for c in catchments if c['id'] == selected_id), None)

        # --- TOP ROW: METRICS ---
        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric(label="Overall Risk Level", value=overall_level, delta=None)
            st.markdown(f"<h3 style='color:{overall_color}'>● {overall_level}</h3>", unsafe_allow_html=True)

        with col2:
            st.metric(label="7-Day Rainfall", value=f"{drivers.get('rain_7d_mm', 0)} mm")

        with col3:
            st.metric(label="Current Soil Moisture", value=f"{drivers.get('soil_now_m3m3', 0)} m³/m³")

        st.markdown("---")

        # --- MIDDLE ROW: MAP & DETAILS ---
        col_map, col_details = st.columns([2, 1])

        with col_map:
            st.subheader("Catchment Location")
            if selected_c:
                m = folium.Map(location=[selected_c['lat'], selected_c['lon']], zoom_start=10, tiles="OpenStreetMap")
                folium.Marker(
                    [selected_c['lat'], selected_c['lon']],
                    popup=f"{selected_c['name']} ({overall_level} Risk)",
                    icon=folium.Icon(color=overall_color if overall_color != 'grey' else 'gray', icon='info-sign')
                ).add_to(m)
                st_folium(m, width=700, height=400)

        with col_details:
            st.subheader("7-Day Horizon Details")
            rf = h7d.get("river_flood", {})
            wl = h7d.get("waterlogging", {})

            st.write(f"**River Flood Risk:** {rf.get('level', 'N/A').upper()} (Score: {rf.get('score', 0)})")
            st.write(f"**Waterlogging Risk:** {wl.get('level', 'N/A').upper()} (Score: {wl.get('score', 0)})")

            st.markdown("---")
            st.caption(f"Data Status: {risk.get('data_status', 'unknown')}")
            if risk.get('data_status') == 'fallback':
                st.warning("⚠️ Live weather data is currently unavailable. Showing safe fallback status.")