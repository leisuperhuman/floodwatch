ACTIONS = {
    "river_flood": {
        "en": [
            "Move livestock to high ground",
            "Protect stored grain and farm inputs",
            "Do not cross rising rivers",
        ],
        "ny": [
            "Samutsani ziweto ku malo okwera",
            "Tetezani mbewu zosungidwa ndi zida za ulimi",
            "Musadutse mitsinje yosefukira",
        ],
    },
    "waterlogging": {
        "en": [
            "Clear drainage trenches today",
            "Harvest early-maturing intercrops",
            "Avoid working waterlogged fields",
        ],
        "ny": [
            "Yeretsani ngalande zotayira madzi lero",
            "Kololani mbewu zakupsa msanga",
            "Pewani kugwira ntchito m'minda yodzaza madzi",
        ],
    },
}

# Concise variants used inside SMS to stay within one 160-char segment.
SMS_ACTIONS = {
    "river_flood": {
        "en": ["move livestock uphill", "protect stored grain", "avoid crossing rivers"],
        "ny": ["samutsani ziweto ku malo okwera", "tetezani mbewu zosungidwa", "musadutse mitsinje"],
    },
    "waterlogging": {
        "en": ["clear drains today", "harvest early crops", "avoid waterlogged fields"],
        "ny": ["yeretsani ngalande lero", "kololani mbewu zakupsa", "pewani minda yodzaza madzi"],
    },
}

ACTIVE = ("high", "severe")
HAZARDS = ("river_flood", "waterlogging")


def _merge(hazards, table, lang, cap=3):
    """Round-robin across hazards so no hazard's top action is cut."""
    out = []
    for i in range(3):
        for k in hazards:
            lst = table[k][lang]
            if i < len(lst) and len(out) < cap:
                out.append(lst[i])
    return out


def build_advisory(c, risk):
    h7 = risk["horizon_7d"]
    h14 = risk["horizon_14d"]
    d = risk["drivers"]
    name = c["name_en"]

    active7 = [k for k in HAZARDS if h7[k]["level"] in ACTIVE]
    prep = [k for k in HAZARDS
            if k not in active7 and h14[k]["level"] in ACTIVE]
    alert_set = active7 + prep
    watch = [k for k in HAZARDS
             if k not in alert_set and h7[k]["level"] == "moderate"]

    en_actions = _merge(alert_set, ACTIONS, "en")
    ny_actions = _merge(alert_set, ACTIONS, "ny")
    en_sms = _merge(alert_set, SMS_ACTIONS, "en")
    ny_sms = _merge(alert_set, SMS_ACTIONS, "ny")

    if alert_set:
        severe = any(h7[k]["level"] == "severe" or h14[k]["level"] == "severe"
                     for k in alert_set)
        lvl = "SEVERE" if severe else "HIGH"
        if active7 and prep:
            win_en, win_ny = "7-14d", "7-14"
        elif active7:
            win_en, win_ny = "7d", "7"
        else:
            win_en, win_ny = "14d", "14"
        sms_en = (f"FLOOD WATCH {name}: {lvl} flood risk next {win_en} "
                  f"({d['rain_7d_mm']}mm). " + "; ".join(en_sms) + ".")
        sms_ny = (f"FLOOD WATCH {name}: Chiwopsezo CHACHIKULU m'masiku {win_ny} "
                  f"({d['rain_7d_mm']}mm). " + "; ".join(ny_sms) + ".")
    elif watch:
        sms_en = (f"FLOOD WATCH {name}: Moderate flood risk next 7d. "
                  f"Monitor conditions; request updates anytime.")
        sms_ny = (f"FLOOD WATCH {name}: Chiwopsezo chapakati m'masiku 7. "
                  f"Khalani tcheru; funsani chidziwitso chatsopano.")
    else:
        sms_en = f"FLOOD WATCH {name}: No major flood risk next 7d. No action needed."
        sms_ny = (f"FLOOD WATCH {name}: Palibe chiwopsezo chachikulu m'masiku 7. "
                  f"Palibe chomwe muchite pano.")

    return {
        "catchment": name,
        "overall_level": risk["overall_level"],
        "active_hazards_7d": active7,
        "prep_hazards_14d": prep,
        "actions": {"en": en_actions, "ny": ny_actions},
        "sms": {
            "en": sms_en,
            "chars_en": len(sms_en),
            "ny": sms_ny,
            "chars_ny": len(sms_ny),
        },
    }