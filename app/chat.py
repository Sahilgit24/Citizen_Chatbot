"""Chat flow: question -> API -> data (dummy or live) -> RAG answer layer.

  detect_api()        which API answers the question
  mock_data / client  where the raw data comes from (USE_DUMMY_DATA switch)
  rag.render()        how the data is reframed into the displayed answer
"""
import os

import httpx
from dotenv import load_dotenv

from . import rag
from .api_client import call_api
from .api_registry import APIS
from .mock_data import DEMO_CITIZEN, mock_response
from .questions import QUESTION_LOOKUP, QUESTIONS, normalize

load_dotenv()

__all__ = ["QUESTIONS", "detect_api", "dummy_data_enabled", "process_chat"]


def dummy_data_enabled() -> bool:
    """USE_DUMMY_DATA=true in .env answers every question from data/dummy_api/."""
    return os.getenv("USE_DUMMY_DATA", "false").strip().lower() in {"1", "true", "yes"}


def understand(message: str) -> tuple[str, dict] | None:
    """Work out which API and answer guide fit the question, or None if unsure."""
    known = QUESTION_LOOKUP.get(normalize(message))
    if known:
        return known["api"], rag.retrieve(known["api"], message)
    ranked = rag.understand(message)
    if ranked and ranked[0][0] >= rag.MIN_SCORE:
        guide = ranked[0][1]
        return guide["api"], guide
    return None


def detect_api(message: str) -> str | None:
    match = understand(message)
    return match[0] if match else None


def _first_question_per_topic(limit: int = 4) -> list[str]:
    seen, out = set(), []
    for q in QUESTIONS:
        if q["topic"] not in seen:
            seen.add(q["topic"])
            out.append(q["question"])
    return out[:limit]


def _not_understood(message: str) -> dict:
    ideas = rag.suggestions(message)
    if ideas:
        return {
            "answer": "Sorry, I didn't understand that. Did you mean:\n"
            + "\n".join(f"{i}. {q}" for i, q in enumerate(ideas, 1)),
            "suggestions": ideas,
        }
    # Nothing is even close: say what the chatbot covers instead of guessing.
    return {
        "answer": "Sorry, I can't answer that yet. I can help with complaints, garbage vehicles, "
        "public toilets, blood donors, city information, how to reach the city, and districts and zones. "
        "Tap Topics to see the questions you can ask, or try one of these:",
        "suggestions": _first_question_per_topic(),
    }


def _api_label(api_name: str) -> str:
    api = APIS[api_name]
    return f"{api['method']} {api['path']}"


async def process_chat(
    message: str,
    latitude: float | None = None,
    longitude: float | None = None,
) -> dict:
    chat_reply = rag.small_talk(message)
    if chat_reply:
        return {"answer": chat_reply["reply"], "answer_guide": chat_reply["id"]}
    match = understand(message)
    if not match:
        return _not_understood(message)
    api_name, guide = match
    if api_name is None:
        # A guide with a direct reply: something the app cannot answer yet. No API is called.
        return {"answer": guide["reply"], "answer_guide": guide["id"]}

    result: dict = {"api_used": _api_label(api_name)}
    known = QUESTION_LOOKUP.get(normalize(message))
    if known and known.get("note"):
        result["note"] = known["note"]
    location = (latitude, longitude) if latitude is not None and longitude is not None else None

    if dummy_data_enabled():
        result["dummy_data"] = True
        if api_name == "grievance_status":
            result["note"] = f"Dummy data: shown as if {DEMO_CITIZEN['name']} is logged in."
        payload = mock_response(api_name)
    else:
        if api_name == "grievance_status":
            # Citizen-specific: needs the logged-in citizen's registered mobile number.
            # This page has no citizen login, and a number typed by the user must not be used.
            result["answer"] = (
                "Complaint status can only be checked for the logged-in citizen. "
                "This page has no citizen login yet, so the status API was not called."
            )
            return result
        try:
            payload = await call_api(api_name)
        except httpx.HTTPStatusError as error:
            result["answer"] = f"Unable to retrieve the information right now (API returned HTTP {error.response.status_code})."
            return result
        except (httpx.RequestError, ValueError):
            result["answer"] = "Unable to retrieve the information right now."
            return result

    rendered = rag.render(api_name, payload, message, location, guide)
    result["answer"] = rendered["answer"]
    result["answer_guide"] = rendered["guide"]
    return result
