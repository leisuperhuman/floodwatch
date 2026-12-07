import logging
import os

log = logging.getLogger("floodwatch.delivery")

AT_USERNAME = os.getenv("AT_USERNAME", "sandbox")
AT_API_KEY = os.getenv("AT_API_KEY", "")     # never hard-code keys in source


def _get_sms_client():
    """Return Africa's Talking SMS client, or None if no credentials exist."""
    if not AT_API_KEY:
        return None
    try:
        from africastalking import AfricaTalking
        at = AfricaTalking(AT_USERNAME, AT_API_KEY)
        at.initialize()
        return at.sms
    except Exception as exc:
        log.error("Africa's Talking init failed: %s", exc)
        return None


def send_sms(phone: str, message: str) -> dict:
    """Send (or simulate) one SMS. Always returns a status dict."""
    client = _get_sms_client()
    if client is None:
        log.info("[SIMULATED SMS] %s: %s", phone, message)
        return {"status": "simulated", "phone": phone,
                "message": message, "chars": len(message)}
    try:
        res = client.send(message, [phone])
        recipients = res.get("SMSMessageData", {}).get("Recipients", [])
        ok = any(r.get("statusCode") == 101 for r in recipients)
        return {"status": "sent" if ok else "failed", "phone": phone,
                "message": message, "recipients": recipients}
    except Exception as exc:
        return {"status": "failed", "phone": phone, "error": str(exc)}