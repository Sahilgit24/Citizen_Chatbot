"""Chat flow: question -> API -> data (dummy or live) -> RAG answer layer.

  detect_api()        which API answers the question
  mock_data / client  where the raw data comes from (USE_DUMMY_DATA switch)
  rag.render()        how the data is reframed into the displayed answer
"""
import os
from typing import Any

import httpx
from dotenv import load_dotenv

from . import flows, i18n, rag
from .i18n import tr, trf
from .api_client import call_api, submit_api
from .api_registry import APIS
from .mock_data import DEMO_CITIZEN, DEMO_PROFILE, mock_response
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
    if rag.out_of_scope(message):
        return None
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


OUT_OF_SCOPE = (
    "I'm the Citizen App help assistant, so I can only answer questions about this app and its services: "
    "complaints, garbage vehicles and collection, public toilets, blood donors, your city, "
    "how to reach the city, and districts and zones.\n\n"
    "Please ask about one of these, tap Topics, or try:"
)


def with_suggestions(reply: dict, values: list[str], labels: list[str] | None = None) -> dict:
    """Chips: `suggestions` are sent back when tapped (English, what the bot matches on);
    `suggestion_labels` are what the citizen sees, in their language."""
    reply["suggestions"] = values
    reply["suggestion_labels"] = labels or [tr(v) for v in values]
    return reply


def _not_understood(message: str) -> dict:
    # Close to something the app does, but not clear: offer the closest questions.
    ideas = [] if rag.out_of_scope(message) else rag.suggestions(message)
    if ideas:
        shown = [tr(q) for q in ideas]
        return with_suggestions({
            "answer": tr("Sorry, I didn't understand that. Did you mean:") + "\n"
            + "\n".join(f"{i}. {q}" for i, q in enumerate(shown, 1)),
            "answer_guide": "not_understood",
        }, ideas, shown)
    # Not about the app at all (or not words): say what this chatbot is for.
    return with_suggestions({"answer": tr(OUT_OF_SCOPE), "answer_guide": "out_of_scope"}, _first_question_per_topic())


# APIs that answer about the logged-in citizen's own things.
CITIZEN_SPECIFIC = {"grievance_status", "collection_history"}

NOT_AVAILABLE_YET = (
    "House-wise garbage collection history is not available yet: the API for it has not been "
    "provided. You can ask where the garbage vehicles are right now, or report garbage that was not collected."
)


def _api_label(api_name: str) -> str:
    api = APIS[api_name]
    if not api["path"]:
        return "placeholder (no real API yet)"
    return f"{api['method']} {api['path']}"


# ---------- registration conversations (app/flows.py) ----------

def citizen_profile() -> dict | None:
    """The logged-in citizen's profile, used to fill registration forms.

    Dummy mode: the made-up demo citizen. Live: None until the app's login token can be
    verified by this server (the API document has no endpoint for that yet); then this
    should look the citizen up with GetCitizenById. Never built from what is typed in chat.
    """
    return dict(DEMO_PROFILE) if dummy_data_enabled() else None


async def _grievance_types() -> Any:
    return mock_response("grievance_types") if dummy_data_enabled() else await call_api("grievance_types")


def _dummy_tag(reply: dict) -> dict:
    if dummy_data_enabled():
        reply["dummy_data"] = True
    return reply


async def _start_flow(flow: str, message: str) -> dict:
    profile = citizen_profile()
    if profile is None:
        return flows.needs_login()
    if flow == "grievance":
        try:
            types = await _grievance_types()
        except (httpx.HTTPError, ValueError):
            return {"answer": tr("Complaint types could not be loaded right now. Please try again later.")}
        return _dummy_tag(flows.start_grievance(message, types))
    return _dummy_tag(flows.start_blood_donor(message, profile))


async def _continue_flow(message: str, state: dict, photo: tuple[str, bytes, str] | None) -> dict:
    profile = citizen_profile()
    if profile is None:
        return flows.needs_login()
    types = None
    if state["flow"] == "grievance":
        try:
            types = await _grievance_types()
        except (httpx.HTTPError, ValueError):
            return {"answer": tr("Complaint types could not be loaded right now. Please try again."),
                    "state": flows.sign(state)}
        step = flows.continue_grievance(message, state, types)
    else:
        step = flows.continue_blood_donor(message, state, profile)
    if isinstance(step, dict):
        return _dummy_tag(step)
    return await _submit(state, profile, photo, types)


async def _submit(state: dict, profile: dict, photo: tuple[str, bytes, str] | None, types: Any) -> dict:
    done = flows.already_submitted(state)
    if done:
        return done  # Submit sent twice: the same answer, nothing filed again
    grievance = state["flow"] == "grievance"
    if grievance and state.get("with_photo") and photo is None:
        state.pop("with_photo", None)
        return _dummy_tag(flows.next_grievance_step(
            state, flows.grievance_categories(types), "Please attach the photo, or submit without one."))

    api_name = "grievance_submit" if grievance else "blood_donor_registration"
    form = flows.grievance_form(state, profile) if grievance else None
    body = None if grievance else flows.blood_donor_body(state, profile)
    result: dict = {"api_used": _api_label(api_name), "answer_guide": f"flow:{state['flow']}:submitted"}
    if dummy_data_enabled():
        response = flows.dummy_grievance_response() if grievance else flows.dummy_blood_donor_response()
        result["dummy_data"] = True
        result["note"] = tr("Dummy mode: nothing was sent to the municipality, and the number is made up.")
        # So the Android and backend teams can check exactly what would be sent.
        result["request_preview"] = form if grievance else body
    elif not flows.live_submit_allowed():
        result["answer"] = tr("Submitting is switched off on this server (ALLOW_LIVE_SUBMIT is not set), "
                              "so nothing was submitted.")
        return result
    else:
        try:
            files = {"imageFile": photo} if grievance and photo else None
            response = await submit_api(api_name, form=form, files=files, json_body=body)
        except httpx.HTTPStatusError as error:
            result["answer"] = trf("The registration was not accepted (API returned HTTP {code}), so nothing was "
                                   "registered. Please try again later.", code=error.response.status_code)
            return result
        except (httpx.RequestError, ValueError):
            # The request may have reached the server: do not invite a duplicate.
            result["answer"] = (
                tr("The connection failed while submitting, so it is not certain whether it was registered.") + " "
                + tr('Please ask "What is my complaint status?" before trying again.' if grievance
                     else "Please check in the Citizen App before trying again."))
            return result
    result["answer"] = flows.grievance_done(response, bool(photo)) if grievance else flows.blood_donor_done(state)
    return flows.remember_submitted(state, result)


async def process_chat(
    message: str,
    latitude: float | None = None,
    longitude: float | None = None,
    state: str | None = None,
    photo: tuple[str, bytes, str] | None = None,
    lang: str | None = None,
) -> dict:
    """Answer one message, in the app's language (`lang`: en, bn or hi), or in the
    script the citizen typed in (Bengali or Hindi) when no language is given."""
    reply_lang = i18n.choose(lang, message)
    token = i18n.set_lang(reply_lang)
    try:
        result = await _process_chat(message, latitude, longitude, state, photo)
    finally:
        i18n.reset(token)
    result["lang"] = reply_lang
    return result


async def _process_chat(
    message: str,
    latitude: float | None,
    longitude: float | None,
    state: str | None,
    photo: tuple[str, bytes, str] | None,
) -> dict:
    flow_state = flows.read_state(state)
    if state and flow_state is None:
        return {"answer": tr("That registration expired or could not be continued, so nothing was submitted. "
                             "Please start again."), "answer_guide": "flow:expired"}
    if flow_state:
        return await _continue_flow(message, flow_state, photo)
    if flows.START_PREFIX.match(message):
        return await _start_flow("grievance", message)

    chat_reply = rag.small_talk(message)
    if chat_reply:
        return {"answer": tr(chat_reply["reply"]), "answer_guide": chat_reply["id"]}
    match = understand(message)
    if not match:
        return _not_understood(message)
    api_name, guide = match
    if guide.get("flow"):
        return await _start_flow(guide["flow"], message)
    if api_name is None:
        # A guide with a direct reply: something the app cannot answer yet. No API is called.
        return {"answer": tr(guide["reply"]), "answer_guide": guide["id"]}

    result: dict = {"api_used": _api_label(api_name)}
    known = QUESTION_LOOKUP.get(normalize(message))
    if known and known.get("note"):
        result["note"] = known["note"]
    location = (latitude, longitude) if latitude is not None and longitude is not None else None

    demo_location = False
    if dummy_data_enabled():
        result["dummy_data"] = True
        if location is None and guide.get("prepare") == "sort_by_distance":
            # Dummy mode only: measure from the demo citizen's made-up home, so the
            # distance answer can be seen without sharing a real location.
            location, demo_location = DEMO_CITIZEN["location"], True
        if api_name in CITIZEN_SPECIFIC:
            result["note"] = trf("Dummy data: shown as if {name} is logged in.", name=DEMO_CITIZEN["name"])
        if not APIS[api_name]["path"]:
            result["note"] = trf(
                "Placeholder data, shown as if {name} is logged in. "
                "The API document has no API for this yet, so live mode cannot answer it.", name=DEMO_CITIZEN["name"])
        payload = mock_response(api_name)
    else:
        if not APIS[api_name]["path"]:
            # Placeholder API: nothing to call until the backend team provides it.
            result["answer"] = tr(NOT_AVAILABLE_YET)
            result["answer_guide"] = guide["id"]
            return result
        if api_name == "grievance_status":
            # Citizen-specific: needs the logged-in citizen's registered mobile number.
            # This page has no citizen login, and a number typed by the user must not be used.
            result["answer"] = tr(
                "Complaint status can only be checked for the logged-in citizen. "
                "This page has no citizen login yet, so the status API was not called.")
            return result
        try:
            payload = await call_api(api_name)
        except httpx.HTTPStatusError as error:
            result["answer"] = trf("Unable to retrieve the information right now (API returned HTTP {code}).",
                                   code=error.response.status_code)
            return result
        except (httpx.RequestError, ValueError):
            result["answer"] = tr("Unable to retrieve the information right now.")
            return result

    rendered = rag.render(api_name, payload, message, location, guide)
    result["answer"] = rendered["answer"]
    if demo_location:
        result["answer"] += "\n\n" + trf(
            "(Dummy location: the distance is measured from a sample home at {place}, "
            "because your location is not shared.)", place=DEMO_CITIZEN["place"])
    result["answer_guide"] = rendered["guide"]
    if rendered.get("note") and "note" not in result:
        result["note"] = rendered["note"]
    if rendered["guide"] == "report_problem":
        # Offer to register it right here: the chip sends the problem back as a registration.
        with_suggestions(result, [f"Register a complaint: {message.strip()[:200]}"], [tr("Register this complaint")])
    return result
