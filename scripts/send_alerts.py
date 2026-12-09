import os
import africastalking
import psycopg

# --- Configuration ---
DATABASE_URL = os.environ.get("DATABASE_URL")
AT_USERNAME = os.environ.get("AT_USERNAME")
AT_API_KEY = os.environ.get("AT_API_KEY")

if not all([DATABASE_URL, AT_USERNAME, AT_API_KEY]):
    print("❌ Missing environment variables. Check GitHub Secrets.")
    exit(1)

# Initialize AfricasTalking
africastalking.initialize(AT_USERNAME, AT_API_KEY)
sms = africastalking.SMS

# --- Alert Messages ---
MESSAGES = {
    "en": {
        "high": "FLOOD WARNING: High flood risk in your area. Move livestock to high ground. Watch the rivers closely.",
        "severe": "EMERGENCY: Severe flooding expected immediately. Move your family and animals to high ground NOW."
    },
    "ny": {
        "high": "CHENJEZO: Pali ngozi ya madzi m'dera lanu. Sonkhanitsani ziweto kupita pamalo okwera. Samalani mitsinje.",
        "severe": "MWADZIDZIDZI: Madzi akubwera! Thawani ndi banja lanu ndi ziweto kupita pamalo okwera TSOPANO."
    }
}


def send_alerts():
    print("📡 Checking for high-risk catchments...")

    with psycopg.connect(DATABASE_URL) as conn:
        cur = conn.cursor()

        # 1. Find catchments that are currently High or Severe
        cur.execute("SELECT catchment_id, level FROM risk_cache WHERE level IN ('high', 'severe')")
        high_risk_areas = cur.fetchall()

        if not high_risk_areas:
            print("✅ All catchments are safe. No alerts needed.")
            return

        print(f"⚠️ Found {len(high_risk_areas)} high-risk catchments!")

        # 2. For each high-risk area, find registered farmers
        for catchment_id, level in high_risk_areas:
            print(f"\n📍 Processing {catchment_id} ({level.upper()} risk)...")

            cur.execute("SELECT phone, name, language FROM farmers WHERE catchment_id = %s", (catchment_id,))
            farmers = cur.fetchall()

            if not farmers:
                print(f"   No registered farmers for {catchment_id}.")
                continue

            # 3. Send SMS to each farmer
            for phone, name, lang in farmers:
                msg_lang = lang if lang in ["en", "ny"] else "en"
                message_text = MESSAGES[msg_lang].get(level, MESSAGES["en"]["high"])

                if name:
                    message_text = f"Hello {name}. {message_text}"

                try:
                    response = sms.send(message=message_text, recipients=[phone])
                    print(f"   📩 Sent to {phone}: {response[0]['status']}")
                except Exception as e:
                    print(f"   ❌ Failed to send to {phone}: {e}")


if __name__ == "__main__":
    send_alerts()