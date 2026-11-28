"""Dummy API layer: serves fake API responses from data/dummy_api/<api>.json.

Turned on with USE_DUMMY_DATA=true in .env. Each JSON file is what that API
would return, so changing the dummy data never needs a code change.

All names, numbers and places in those files are made up. Shapes follow the API
document where it shows one. The document does not show the response shape of
grievance_status, the vehicle fields of garbage_vehicles, or the JSON wrapper of
zone_list, so those three files are guesses to check against the real API.
"""
import json
from pathlib import Path
from typing import Any

DUMMY_API_DIR = Path(__file__).resolve().parent.parent / "data" / "dummy_api"

# The citizen the demo pretends is logged in. Used only for "my" questions.
DEMO_CITIZEN = {"id": 1001, "mobile": "9000000001", "name": "Demo Citizen"}


def mock_response(api_name: str) -> Any:
    """Read the file fresh each time, so edits show up without a restart."""
    path = DUMMY_API_DIR / f"{api_name}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))
