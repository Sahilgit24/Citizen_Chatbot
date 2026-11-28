"""Predefined citizen questions shown on the front end.

Each question maps to one existing API in api_registry.APIS.
To add a question, add a line here; no API code changes are needed.

Optional "note": shown with the answer when the API cannot fully answer
that specific wording (so we never pretend it does).
"""

_NO_ASSIGNED_VAN = (
    "Garbage vehicles are not assigned to individual citizens or areas. "
    "Finding the nearest vehicle needs vehicle coordinates, and the API document "
    "does not yet describe the vehicle data format, so the nearest vehicle cannot be worked out."
)
_CITY_LEVEL_ONLY = (
    "The How to Reach API only provides general travel information for reaching the city "
    "(by road, train and air). It does not have directions to specific places or offices."
)


def _section(topic: str, api: str, questions: list[str], note: str | None = None, note_for: set[str] | None = None):
    """Build entries for one section. `note` applies to questions in `note_for` (or all if None)."""
    entries = []
    for question in questions:
        entry = {"topic": topic, "question": question, "api": api}
        if note and (note_for is None or question in note_for):
            entry["note"] = note
        entries.append(entry)
    return entries


QUESTIONS = [
    *_section("Complaints", "grievance_types", [
        "What complaint types are available?",
        "What complaints can I raise?",
        "Show available complaint categories.",
        "What types of cleanliness issues can I report?",
        "Which issues can I report?",
    ]),
    *_section("Complaints", "grievance_status", [
        "What is my complaint status?",
        "Has my complaint been resolved?",
        "Show my complaint status.",
        "Is my complaint still pending?",
        "What is the status of my latest complaint?",
    ]),
    *_section("Garbage", "garbage_vehicles", [
        "Where are the garbage vehicles?",
        "Where are the collection vehicles right now?",
        "Show the current garbage vehicle locations.",
        "Where is my garbage van?",
        "Where is the nearest garbage van?",
        "Which garbage vehicle is near me?",
        "Is there a garbage vehicle near me?",
    ], note=_NO_ASSIGNED_VAN, note_for={
        "Where is my garbage van?",
        "Where is the nearest garbage van?",
        "Which garbage vehicle is near me?",
        "Is there a garbage vehicle near me?",
    }),
    *_section("Toilets", "toilets", [
        "Where can I find public toilets?",
        "Show available public toilet locations.",
        "How can I find a public toilet?",
        "Show public toilets near me.",
        "Where is the nearest public toilet?",
        "Are there any public toilets nearby?",
    ]),
    *_section("Blood Donors", "blood_donors", [
        "Show registered blood donors.",
        "Find blood donors.",
        "Are there registered blood donors?",
        "Show available blood donors.",
        "Find a donor for a particular blood group.",
    ]),
    *_section("My City", "city_info", [
        "Tell me about the city",
        "Tell me about my city.",
        "Show my city information.",
        "What information is available about my city?",
        "Give me details about my city.",
    ]),
    *_section("How To Reach", "how_to_reach", [
        "How can I reach the city?",
        "How can I reach important places?",
        "How do I reach the municipal office?",
        "Show me how to reach important city locations.",
        "How can I reach this city facility?",
    ], note=_CITY_LEVEL_ONLY, note_for={
        "How can I reach important places?",
        "How do I reach the municipal office?",
        "Show me how to reach important city locations.",
        "How can I reach this city facility?",
    }),
    *_section("Areas", "district_list", ["Which districts are covered?"]),
    *_section("Areas", "zone_list", ["Which zones are there?"]),
]


def normalize(text: str) -> str:
    return text.lower().strip().rstrip(".?!").strip()


QUESTION_LOOKUP = {normalize(q["question"]): q for q in QUESTIONS}
