import streamlit as st
import requests

# --- CONFIGURATION ---
API_URL = "https://floodwatch-wnnd.onrender.com"

st.set_page_config(
    page_title="Flood Watch: Public Safety",
    page_icon="🛡️",
    layout="centered",
    initial_sidebar_state="collapsed"
)

# --- TRANSLATIONS & ADVICE ---
ADVICE = {
    "en": {
        "title": "🛡️ Flood Watch: Am I Safe?",
        "subtitle": "Check your local flood risk in real-time.",
        "select_area": "Select Your Area",
        "checking": "Checking safety...",
        "no_data": "We are currently checking the weather. Please check back in a few minutes.",
        "api_sleeping": "The server is waking up from sleep. Please wait 30 seconds and refresh the page.",
        "levels": {
            "low": "✅ LOW RISK - You are safe.",
            "moderate": "⚠️ MODERATE RISK - Be careful.",
            "high": "🚨 HIGH RISK - Danger!",
            "severe": "🆘 SEVERE RISK - Emergency!",
            "unknown": "❓ UNKNOWN - Data unavailable."
        },
        "advice": {
            "low": "It is safe to farm, travel, and keep livestock in low areas. The weather is stable.",
            "moderate": "Heavy rain is expected. Watch the rivers. Do not leave children playing near water.",
            "high": "Flood risk is high! Move livestock to higher ground. Prepare to evacuate if water rises.",
            "severe": "EMERGENCY: Severe flooding expected. Move your family and animals to high ground immediately. Follow local authority instructions.",
            "unknown": "Our weather sensors are currently updating. Please wait."
        },
        "metrics": {
            "past_rain": "Rain (Last 7 Days)",
            "future_rain": "Expected Rain (Next 3 Days)",
            "soil": "Soil Wetness"
        }
    },
    "ny": {
        "title": "🛡️ Flood Watch: Kodi Ndili Bwino?",
        "subtitle": "Dziwani ngati kuli ngozi ya madzi m'dera lanu.",
        "select_area": "Sankhani Dera Lanu",
        "checking": "Tikuyang'ana chitetezo...",
        "no_data": "Tikuyang'ana nyengo. Chonde bwerani pambuyo pake.",
        "api_sleeping": "Seva ikudzuka. Chonde dikirani masekondi 30 ndipo bwezeretsani tsamba.",
        "levels": {
            "low": "✅ NGOZI YOCHITA - Muli bwino.",
            "moderate": "⚠️ NGOZI YAKULU - Samalani.",
            "high": "🚨 NGOZI YAIOVIKU - Pali ngozi!",
            "severe": "🆘 NGOZI YAIPITILIRA - Thawani!",
            "unknown": "❓ SIKUDZIWIKA - Palibe chidziwitso."
        },
        "advice": {
            "low": "Mutha kulima ndi kuyenda. Nyengo ili bwino.",
            "moderate": "Mvula yambiri ikubwera. Samalani mitsinje. Musasiye ana kusewera pafupi ndi madzi.",
            "high": "Pali ngozi ya madzi! Sonkhanitsani ziweto kupita pamalo okwera. Konzekerani kuthawa ngati madzi akwera.",
            "severe": "MWADZIDZIDZI: Madzi akubwera! Thawani ndi banja lanu ndi ziweto kupita pamalo okwera tsopano.",
            "unknown": "Makina athu akuyang'ana nyengo. Chonde dikirani."
        },
        "metrics": {
            "past_rain": "Mvula (Masiku 7 apitawo)",
            "future_rain": "Mvula Yoyembekezeka (Masiku 3 akubwerawa)",
            "soil": "Kuthwa kwa Dothi"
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

catchments = get_catchments()
if not catchments:
    st.error("Cannot connect to server. If the API is sleeping, please wait 1 minute and refresh the page.")
    st.stop()

# Use .get('name') to prevent crashing if the 'name' key is missing
selected_id = st.selectbox(
    t["select_area"],
    [c['id'] for c in catchments],
    format_func=lambda x: next((c.get('name', x) for c in catchments if c['id'] == x), x)
)

if selected_id:
    with st.spinner(t["checking"]):
        risk = get_risk(selected_id)

    level = risk.get("overall_level", "unknown")
    data_status = risk.get("data_status", "unknown")

    if data_status == "api_sleeping":
        st.warning(t["api_sleeping"])
    elif data_status in ["db_error", "waiting_for_scheduler"]:
        st.warning(t["no_data"])
    else:
        status_text = t["levels"].get(level, t["levels"]["unknown"])
        advice_text = t["advice"].get(level, t["advice"]["unknown"])

        if level == "low":
            color = "green"
        elif level == "moderate":
            color = "orange"
        elif level in ["high", "severe"]:
            color = "red"
        else:
            color = "gray"

        st.markdown(f"""
        <div style="background-color: {color}; color: white; padding: 20px; border-radius: 10px; text-align: center;">
            <h1 style="margin:0;">{status_text}</h1>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("---")
        st.subheader("What should I do? / Ndi chiyani ndichite?")
        st.write(advice_text)

        # --- UPDATED METRICS SECTION (3 Columns) ---
        drivers = risk.get("drivers", {})
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric(t["metrics"]["past_rain"], f"{drivers.get('rain_7d_mm', 0)} mm")
        with col2:
            # Display the new forecast data!
            st.metric(t["metrics"]["future_rain"], f"{drivers.get('forecast_rain_3d', 0)} mm")
        with col3:
            st.metric(t["metrics"]["soil"], f"{drivers.get('soil_now_m3m3', 0)} m³/m³")

        st.caption(f"Last updated: {risk.get('updated_at', 'Recently')}")