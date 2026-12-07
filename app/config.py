import json
from pathlib import Path

CATCHMENTS = json.loads(
    (Path(__file__).parent / "catchments.json").read_text()
)["catchments"]


def get_catchment(catchment_id: str):
    """Return catchment dict by id, or None."""
    return next((c for c in CATCHMENTS if c["id"] == catchment_id), None)