import asyncio
import logging
from collections import defaultdict

from app.db import SessionLocal, Farmer
from app.config import get_catchment
from app.ingestion import catchment_raw
from app.engine import compute_risk
from app.advisory import build_advisory
from app.delivery import send_sms

log = logging.getLogger("floodwatch.scheduler")

# Thresholds for sending an alert
ALERT_LEVELS = {"high", "severe"}


async def run_daily_broadcast():
    """Main scheduler function. Call this via cron or GitHub Actions."""
    log.info("--- Starting Daily Flood Watch Broadcast ---")

    db = SessionLocal()
    try:
        # 1. Fetch all active farmers
        farmers = db.query(Farmer).filter(Farmer.active.is_(True)).all()
        if not farmers:
            log.info("No active farmers registered. Exiting.")
            return

        # 2. Group farmers by catchment to optimize risk computation
        # Structure: { "zomba_plain": [farmer1, farmer2], ... }
        catchment_farmers = defaultdict(list)
        for f in farmers:
            if get_catchment(f.catchment_id):  # Ensure catchment still exists
                catchment_farmers[f.catchment_id].append(f)

        log.info(f"Processing {len(catchment_farmers)} catchments for {len(farmers)} farmers.")

        # 3. Process each catchment
        for catchment_id, farmers_in_catchment in catchment_farmers.items():
            c = get_catchment(catchment_id)

            # Compute risk for this catchment (NOW properly awaited)
            dates, hist, soil_hist, rain14, soil_now = await catchment_raw(c)
            risk = compute_risk(c, dates, hist, soil_hist, rain14, soil_now)

            # Check if risk meets threshold
            if risk["overall_level"] in ALERT_LEVELS:
                log.info(f"ALERT TRIGGERED for {c['name_en']}: {risk['overall_level']}")

                # Build advisory
                adv = build_advisory(c, risk)

                # Send SMS to each farmer in their language
                for farmer in farmers_in_catchment:
                    lang = farmer.language if farmer.language in ("en", "ny") else "ny"
                    message = adv["sms"][lang]

                    # Send (or simulate)
                    result = send_sms(farmer.phone, message)
                    log.info(f"Sent to {farmer.phone} ({lang}): {result['status']}")
            else:
                log.info(f"{c['name_en']}: {risk['overall_level']} - No alert needed.")

    finally:
        db.close()
    log.info("--- Broadcast Complete ---")


if __name__ == "__main__":
    # Configure basic logging for the script
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    # Run the async function
    asyncio.run(run_daily_broadcast())