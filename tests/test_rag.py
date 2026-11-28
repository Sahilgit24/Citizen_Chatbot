"""Tests for the dummy API data and the RAG answer layer."""
import asyncio

import pytest

from app import chat, rag
from app.mock_data import mock_response
from app.questions import QUESTIONS


@pytest.fixture(autouse=True)
def dummy_mode(monkeypatch):
    monkeypatch.setenv("USE_DUMMY_DATA", "true")


def ask(message, lat=None, lon=None):
    return asyncio.run(chat.process_chat(message, lat, lon))


@pytest.mark.parametrize("question", [q["question"] for q in QUESTIONS])
def test_every_question_has_dummy_data_and_a_guide(question):
    result = ask(question)
    assert result["dummy_data"] is True
    assert result["answer_guide"]
    assert result["answer"] and result["answer"] != rag.NO_DATA


def test_every_api_has_a_dummy_file_and_a_guide():
    guided = {g["api"] for g in rag.load_guides()}
    for api in {q["api"] for q in QUESTIONS}:
        assert mock_response(api) is not None, api
        assert api in guided, api


@pytest.mark.parametrize("message,guide", [
    ("What types of cleanliness issues can I report?", "cleanliness_issues"),
    ("Has my complaint been resolved?", "complaint_resolved"),
    ("Is my complaint still pending?", "complaint_pending"),
    ("What is the status of my latest complaint?", "complaint_latest"),
    ("What is my complaint status?", "complaint_status"),
    ("Where can I find public toilets?", "toilets_list"),
    ("Where is the nearest public toilet?", "toilets_nearest"),
    ("Find O+ donors", "blood_donors_group"),
    ("Show registered blood donors.", "blood_donors_all"),
])
def test_retrieval_picks_the_right_guide(message, guide):
    assert ask(message)["answer_guide"] == guide


def test_blood_group_filter_and_contacts_hidden():
    answer = ask("I need AB negative blood")["answer"]
    assert "AB-" in answer and "Donor Five" in answer
    assert "Donor One" not in answer
    for donor in mock_response("blood_donors")["bloodDonorDetails"]:
        assert donor["bD_Mobile"] not in ask("Show registered blood donors.")["answer"]


def test_nearest_toilets_sorted_by_distance():
    answer = ask("Where is the nearest public toilet?", 22.5645, 88.3510)["answer"]
    lines = [l for l in answer.splitlines() if l[:1].isdigit()]
    assert lines[0].startswith("1. Esplanade Public Toilet") and "(0.0 km away)" in lines[0]


def test_nearest_toilets_without_location_says_so():
    assert "location is not available" in ask("Where is the nearest public toilet?")["answer"]


def test_pending_only_hides_resolved():
    answer = ask("Is my complaint still pending?")["answer"]
    assert "In Progress" in answer and "Resolved" not in answer


def test_live_mode_still_does_not_call_status_without_login(monkeypatch):
    monkeypatch.setenv("USE_DUMMY_DATA", "false")
    result = ask("What is my complaint status?")
    assert "not called" in result["answer"]
    assert "dummy_data" not in result


# Differently-worded questions: synonyms, typos, Hinglish. Add a line when a
# citizen's wording is misunderstood, then teach it in data/rag/.
CASES = [
    ("what complains are avaliable ?", "complaint_types"),
    ("what complaints can i make", "complaint_types"),
    ("list of grievance categories", "complaint_types"),
    ("what kind of problems can I report", "complaint_types"),
    ("types of shikayat", "complaint_types"),
    ("what complaint options do i have", "complaint_types"),
    ("cleanliness complaints i can raise", "cleanliness_issues"),
    ("status of my complaint", "complaint_status"),
    ("track my grievance", "complaint_status"),
    ("complain status", "complaint_status"),
    ("meri shikayat ka status kya hai", "complaint_status"),
    ("what happened to my complaint", "complaint_status"),
    ("is my problem solved", "complaint_resolved"),
    ("has my grievance been fixed", "complaint_resolved"),
    ("is my complaint still open", "complaint_pending"),
    ("any pending complaints", "complaint_pending"),
    ("my last complaint", "complaint_latest"),
    ("where is the garbage truck", "garbage_vehicles"),
    ("kachra gaadi kahan hai", "garbage_vehicles"),
    ("trash van location", "garbage_vehicles"),
    ("garbge vehical near me", "garbage_vehicles"),
    ("where is the washroom", "toilets_list"),
    ("public toilit", "toilets_list"),
    ("nearest restroom", "toilets_nearest"),
    ("toilet near me", "toilets_nearest"),
    ("blood donor list", "blood_donors_all"),
    ("who can donate blood", "blood_donors_all"),
    ("need O+ blood", "blood_donors_group"),
    ("b negative donor", "blood_donors_group"),
    ("tell me about kolkata city", "city_info"),
    ("city details", "city_info"),
    ("how to travel to the city", "how_to_reach"),
    ("route to municipal office", "how_to_reach"),
    ("how do i come to the city by train", "how_to_reach"),
    ("list of districts", "districts"),
    ("which jila are covered", "districts"),
    ("show wards", "zones"),
    ("zone list", "zones"),
    # Describing a problem -> how to report it
    ("garbage not collected from my street, how to complain", "report_problem"),
    ("kachra nahi utha", "report_problem"),
    ("street light not working", "report_problem"),
    ("dead animal on road", "report_problem"),
    ("open drain complaint", "report_problem"),
    ("the toilet is very dirty", "report_problem"),
    # Casual wordings
    ("did anyone fix my complaint", "complaint_resolved"),
    ("where can I pee", "toilets_list"),
    ("what is famous here", "city_info"),
    ("tell me about kolkata", "city_info"),
    ("garbage", "garbage_vehicles"),
    ("garbage collection timing", "garbage_vehicles"),
    # Things the app cannot do yet -> direct reply, no API
    ("how to register on the app", "app_account"),
    ("pay my property tax", "payments"),
    ("my notifications", "notifications"),
    ("what is my house id", "citizen_details"),
    ("when was my garbage collected", "collection_history"),
    ("book a train ticket", "bookings"),
    # Unseen wordings used to check the knowledge generalises
    ("rubbish piling up near my house, nobody came", "report_problem"),
    ("the nala is choked", "report_problem"),
    ("toilet ka paani nahi aa raha", "report_problem"),
    ("mosquito problem in my area", "report_problem"),
    ("garbage truck kab aayega", "garbage_vehicles"),
    ("my complaint is it done yet", "complaint_resolved"),
    ("my pending shikayat", "complaint_pending"),
    ("lavatory around here?", "toilets_nearest"),
    ("is there a sulabh complex nearby", "toilets_nearest"),
    ("anyone having A+ blood", "blood_donors_group"),
    ("places to visit in the city", "city_info"),
    ("how far is the railway station", "how_to_reach"),
    ("how do i get here by train", "how_to_reach"),
    ("what wards exist", "zones"),
    ("sign in problem", "app_account"),
    ("water bill", "payments"),
    ("any news for me", "notifications"),
]
NOT_UNDERSTOOD = ["what is the weather today", "who is the mayor", "asdfgh"]


@pytest.mark.parametrize("message,guide", CASES)
def test_understands_other_wordings(message, guide):
    match = chat.understand(message)
    assert match is not None, message
    assert match[1]["id"] == guide


@pytest.mark.parametrize("message", NOT_UNDERSTOOD)
def test_unrelated_questions_get_suggestions(message):
    result = ask(message)
    assert result["answer"].startswith("Sorry, I")
    assert result["suggestions"]


@pytest.mark.parametrize("message,guide", [
    ("hello", "greeting"),
    ("Hi sir", "greeting"),
    ("good morning", "greeting"),
    ("thank you so much", "thanks"),
    ("ok bye", "thanks"),
    ("help", "help"),
    ("what can you do", "help"),
    ("namaste", "greeting"),
    ("thanks bro", "thanks"),
])
def test_small_talk_gets_a_direct_reply(message, guide):
    result = ask(message)
    assert result["answer_guide"] == guide
    assert "api_used" not in result


def test_greeting_with_a_question_still_answers_the_question():
    assert ask("hi, where is the nearest toilet")["answer_guide"] == "toilets_nearest"


def test_unsupported_feature_replies_without_calling_an_api(monkeypatch):
    monkeypatch.setenv("USE_DUMMY_DATA", "false")
    result = ask("pay my property tax")
    assert result["answer_guide"] == "payments"
    assert "api_used" not in result and "can't" in result["answer"]


@pytest.mark.parametrize("message,first_line", [
    ("garbage not collected from my street", 'This sounds like "Garbage not collected" under Garbage.'),
    ("the drain is blocked", 'This sounds like "Blocked drain" under Drainage.'),
    ("public toilet is dirty", "This fits the Public Toilet category."),
    ("nobody picked up the garbage", 'This sounds like "Garbage not collected" under Garbage.'),
    ("dead animal lying on the road", 'This sounds like "Dead animal on road" under Cleanliness.'),
    ("sewage is overflowing everywhere", 'This sounds like "Sewage overflow" under Drainage.'),
])
def test_reported_problem_is_matched_to_its_issue(message, first_line):
    lines = ask(message)["answer"].splitlines()
    assert lines[0] == first_line
    category = first_line.split("under ")[-1].rstrip(".") if "under" in first_line else "Public Toilet"
    assert lines[2].startswith(f"1. {category}")


def test_unknown_problem_lists_all_categories():
    answer = ask("street light not working")["answer"]
    assert answer.startswith("You can report it in the app under one of these 4 complaint categories:")


def test_typo_correction_does_not_change_word_length_much():
    kb = rag.knowledge()
    assert "water" not in rag._tokens("weather", kb)
    assert rag._tokens("toilit", kb) == {"toilet"}


@pytest.mark.parametrize("message,expected,not_expected", [
    ("capital of west bengal", "capital of West Bengal", "Victoria Memorial"),
    ("which river flows through kolkata", "Hooghly River", "Victoria Memorial"),
    ("famous monuments in the city", "Victoria Memorial", "door-to-door"),
])
def test_city_question_shows_only_the_paragraph_that_answers_it(message, expected, not_expected):
    result = ask(message)
    assert result["answer_guide"] == "city_info"
    assert expected in result["answer"] and not_expected not in result["answer"]


def test_general_city_question_shows_everything():
    answer = ask("tell me about my city")["answer"]
    assert "Hooghly" in answer and "Victoria Memorial" in answer and "door-to-door" in answer


def test_city_fact_not_in_data_says_so():
    answer = ask("population of the city")["answer"]
    assert answer.startswith("I couldn't find that in the city information.")


def test_question_with_no_match_lists_what_the_bot_covers():
    result = ask("who is the chief minister")
    assert result["answer"].startswith("Sorry, I can't answer that yet.")
    assert len(result["suggestions"]) == 4


@pytest.mark.parametrize("message,expected_first", [
    ("near kolkata sation whcih is  the public toilet ?", "1. Sealdah Station Toilet"),
    ("toilet in salt lake", "1. Salt Lake City Centre Toilet"),
    ("washroom near howrah", "1. Howrah Bus Stand Toilet"),
    ("toilet near gariahat market", "1. Gariahat Market Toilet"),
])
def test_toilet_at_a_named_place(message, expected_first):
    lines = ask(message, 22.5645, 88.3510)["answer"].splitlines()
    assert lines[0] == "Public toilets at the place you asked about:"
    assert lines[1].startswith(expected_first)


def test_toilet_at_unknown_place_says_so_and_lists_all():
    answer = ask("toilet near airport")["answer"]
    assert "couldn't find a public toilet at the place you named" in answer
    assert "Esplanade" in answer and "Gariahat" in answer


@pytest.mark.parametrize("message", ["i need a toilet urgently", "toilet near me", "public toilets in kolkata"])
def test_no_place_named_is_not_a_place_search(message):
    answer = ask(message)["answer"]
    assert "place you" not in answer and "Gariahat" in answer


def test_misspelled_filler_words_are_ignored():
    assert rag._tokens("whcih wehre", rag.knowledge()) == set()
