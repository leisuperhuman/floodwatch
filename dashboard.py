import streamlit as st
import requests

# --- CONFIGURATION ---
API_URL = "https://floodwatch-wnnd.onrender.com"

st.set_page_config(
    page_title="Flood Watch: AEDO Expert Dashboard",
    page_icon="🌊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- TRANSLATIONS & AEDO ADVICE ---
ADVICE = {
    "en": {
        "title": "🌊 Flood Watch: AEDO Expert Dashboard",
        "subtitle": "Real-time hydrological risk monitoring for Malawi catchments.",
        "select_area": "Select Catchment Area",
        "checking": "Fetching live telemetry...",
        "no_data": "Data unavailable. The daily scheduler may still be running.",
        "api_sleeping": "API server is waking up. Please wait 30-60 seconds and refresh.",
        "levels": {
            "low": "✅ LOW RISK",
            "moderate": "⚠️ MODERATE RISK",
            "high": "🚨 HIGH RISK",
            "severe": "🆘 SEVERE RISK",
            "unknown": "❓ UNKNOWN STATUS"
        },
        "metrics": {
            "past_rain": "Rain (Last 7 Days)",
            "future_rain": "Forecast (Next 3 Days)",
            "soil": "Soil Moisture (Current)",
            "score": "Risk Score (0-100)"
        },
        "actions": {
            "low": "No immediate action required. Continue standard agricultural extension duties.",
            "moderate": "Issue advisory to local farmers. Monitor river levels and low-lying bridges.",
            "high": "Activate emergency protocols. Advise farmers to move livestock to high ground. Prepare evacuation routes.",
            "severe": "IMMEDIATE ACTION: Coordinate with local disaster management. Evacuate vulnerable populations. Deploy emergency resources.",
            "unknown": "Await data refresh. Check API and database connectivity."
        }
    },
    "ny": {
        "title": "🌊 Flood Watch: Dashibodi ya Akatswiri (AEDO)",
        "subtitle": "Kuyang'anira ngozi ya madzi nthawi yeniyeni.",
        "select_area": "Sankhani Dera",
        "checking": "Tikufufuza deta...",
        "no_data": "Palibe deta. Makina akhoza kukhala akugwira ntchito.",
        "api_sleeping": "Seva ikudzuka. Chonde dikirani masekondi 30 ndipo bwezeretsani.",
        "levels": {
            "low": "✅ NGOZI YOCHITA",
            "moderate": "⚠️ NGOZI YAKULU",
            "high": "🚨 NGOZI YAIOVIKU",
            "severe": "🆘 NGOZI YAIPITILIRA",
            "unknown": "❓ SIKUDZIWIKA"
        },
        "metrics": {
            "past_rain": "Mvula (Masiku 7 apitawo)",
            "future_rain": "Mvula Yoyembekezeka (Masiku 3)",
            "soil": "Kuthwa kwa Dothi",
            "score": "Chiwerengero cha Ngozi"
        },
        "actions": {
            "low": "Palibe chofunikira. Pitirizani ndi ntchito zanu za tsiku ndi tsiku.",
            "moderate": "Lembetsani alangizo kwa alimi. Yang'anani mitsinje ndi ma bridge.",
            "high": "Yambitsani njira zothetsera ngozi. Alangizani alimi kusamutsa ziweto.",
            "severe": "NTCHITO YOFUNIKA KWAMBIRI: Thawani anthu. Tumizani thandizo la mwadzano.",
            "unknown": "Dikirani deta. Yang'anani makina."
        }
    }
}


# --- DATA FETCHING ---
@st.cache_data(ttl=300)
def get_catchments():
    try:
        response = requests.get(f"{API_URL}/catchments", timeout=60)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException:
        return []


@st.cache_data(ttl=300)
def get_risk(catchment_id):
    try:
        response = requests.get(f"{API_URL}/risk/{catchment_id}", timeout=60)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException:
        return {"overall_level": "unknown", "data_status": "api_sleeping"}


# --- MAIN APP ---
lang = st.sidebar.radio("Language / Chilankhulo", ["English", "Chichewa"], index=0)
lang_key = "en" if lang == "English" else "ny"
t = ADVICE[lang_key]

st.title(t["title"])
st.markdown(f"*{t['subtitle']}*")
st.markdown("---")

# Sidebar selection
catchments = get_catchments()
if not catchments:
    st.error("Cannot connect to server. If the API is sleeping, please wait 1 minute and refresh.")
    st.stop()

selected_id = st.sidebar.selectbox(
    t["select_area"],
    [c['id'] for c in catchments],
    format_func=lambda x: next((c.get('name', x) for c in catchments if c['id'] == x), x)  # <-- Fixed crash here too!
)

# Main Content Area
if selected_id:
    with st.spinner(t["checking"]):
        risk = get_risk(selected_id)

    level = risk.get("overall_level", "unknown")
    data_status = risk.get("data_status", "unknown")
    updated_at = risk.get("updated_at", "Unknown")

    # Status Handling
    if data_status == "api_sleeping":
        st.warning(t["api_sleeping"])
        st.stop()
    elif data_status in ["db_error", "waiting_for_scheduler"]:
        st.warning(t["no_data"])
        st.stop()

    # --- TOP METRICS ROW ---
    drivers = risk.get("drivers", {})

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric(t["metrics"]["past_rain"], f"{drivers.get('rain_7d_mm', 0)} mm")
    with col2:
        # THE NEW FORECAST METRIC
        st.metric(t["metrics"]["future_rain"], f"{drivers.get('forecast_rain_3d', 0)} mm")
    with col3:
        st.metric(t["metrics"]["soil"], f"{drivers.get('soil_now_m3m3', 0)} m³/m³")
    with col4:
        st.metric(t["metrics"]["score"], f"{risk.get('score', 0)}")

    st.markdown("---")

    # --- RISK LEVEL & ACTIONS ---
    col_status, col_action = st.columns([1, 2])

    with col_status:
        status_text = t["levels"].get(level, t["levels"]["unknown"])
        if level == "low":
            color = "green"
        elif level == "moderate":
            color = "orange"
        elif level in ["high", "severe"]:
            color = "red"
        else:
            color = "gray"

        st.markdown(f"""
        <div style="background-color: {color}; color: white; padding: 20px; border-radius: 10px; text-align: center; height: 100%;">
            <h2 style="margin:0;">{status_text}</h2>
            <p style="margin-top:10px; font-size: 0.9em;">Last Updated: {updated_at[:16] if len(updated_at) > 16 else updated_at}</p>
        </div>
        """, unsafe_allow_html=True)

    with col_action:
        st.subheader("Recommended Actions / Zomwe Muyenera Kuchita")
        action_text = t["actions"].get(level, t["actions"]["unknown"])
        st.info(action_text)

    # --- RAW DATA TABLE (For Experts) ---
    st.markdown("---")
    st.subheader("Raw Telemetry Data")
    st.json(risk)