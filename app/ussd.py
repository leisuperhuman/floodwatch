from app.config import CATCHMENTS, get_catchment
from app.db import SessionLocal, Farmer, normalize_phone
from app.ingestion import catchment_raw
from app.engine import compute_risk
from app.advisory import build_advisory

AREAS = CATCHMENTS


def _get_farmer(phone):
    db = SessionLocal()
    try:
        f = (db.query(Farmer)
             .filter(Farmer.phone == phone, Farmer.active.is_(True))
             .first())
        if f is None:
            return None
        return {"id": f.id, "language": f.language,
                "catchment_id": f.catchment_id}
    finally:
        db.close()


def _register(phone, catchment_id, lang):
    db = SessionLocal()
    try:
        f = db.query(Farmer).filter(Farmer.phone == phone).first()
        if f:
            f.catchment_id = catchment_id
            f.language = lang
            f.active = True
        else:
            f = Farmer(phone=phone, language=lang, catchment_id=catchment_id)
            db.add(f)
        db.commit()
    finally:
        db.close()


def _set_language(phone, lang):
    db = SessionLocal()
    try:
        f = db.query(Farmer).filter(Farmer.phone == phone).first()
        if f:
            f.language = lang
            db.commit()
            return True
        return False
    finally:
        db.close()


def _area_menu(lang):
    head = "CON Sankhani dera:" if lang == "ny" else "CON Choose your area:"
    lines = [f"{i + 1}. {c['name_en']}" for i, c in enumerate(AREAS)]
    return head + "\n" + "\n".join(lines)


async def _risk_end(catchment_id, lang):
    c = get_catchment(catchment_id)
    dates, hist, soil_hist, rain14, soil_now = await catchment_raw(c)
    risk = compute_risk(c, dates, hist, soil_hist, rain14, soil_now)
    adv = build_advisory(c, risk)
    return "END " + adv["sms"][lang]          # ≤160 chars: fits one USSD page


async def handle_ussd(phone_raw: str, text: str) -> str:
    phone = normalize_phone(phone_raw)
    farmer = _get_farmer(phone)
    lang = farmer["language"] if farmer else "ny"
    parts = text.split("*") if text else []

    # ---- main menu ----
    if not parts:
        if lang == "ny":
            return ("CON FLOOD WATCH\n1. Onani chiwopsezo\n"
                    "2. Lembetsani/sinthani dera\n3. Chinenero")
        return ("CON FLOOD WATCH\n1. Check my risk\n"
                "2. Register/change area\n3. Language")

    choice = parts[0]

    # ---- risk / registration ----
    if choice in ("1", "2"):
        if len(parts) == 1:
            if choice == "1" and farmer:
                return await _risk_end(farmer["catchment_id"], lang)
            return _area_menu(lang)
        try:
            idx = int(parts[1]) - 1
            c = AREAS[idx]
        except (ValueError, IndexError):
            return "END Invalid choice." if lang == "en" else "END Sankho cholakwika."
        _register(phone, c["id"], lang)
        if choice == "1":
            return await _risk_end(c["id"], lang)
        msg = f"END Mwalembetsedwa: {c['name_en']}" if lang == "ny" \
            else f"END Registered: {c['name_en']}"
        return msg

    # ---- language ----
    if choice == "3":
        if len(parts) == 1:
            return "CON 1. Chichewa\n2. English"
        new_lang = "ny" if parts[1] == "1" else "en"
        if not _set_language(phone, new_lang):
            return ("END Register first (option 2)." if new_lang == "en"
                    else "END Lembetsani kaye (nambala 2).")
        return ("END Language: English" if new_lang == "en"
                else "END Chinenero: Chichewa")

    return "END Invalid choice." if lang == "en" else "END Sankho cholakwika."