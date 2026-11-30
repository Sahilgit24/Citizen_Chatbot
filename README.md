# Citizen App Help

## Run it

```powershell
cd D:\ChatBot\Citizen_Chat_Bot\chatbot
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/`. The page is a preview of the Citizen App on a phone: a home screen with service tiles, and the help chat behind the round button in the bottom-right corner. On a computer it is shown inside a phone frame; on a narrow screen (a phone, or the browser's device toolbar) it fills the screen. Tapping a service tile opens the chat and asks that service's question. In the chat, **Topics** lists every question the chatbot can answer; tap one to see its answer and the API that produced it, or type your own question.

Links can open the chat directly: `/#chat` opens it, `/#ask=Where%20is%20the%20nearest%20public%20toilet%3F` opens it and asks. The page itself is `app/static/index.html`; edits to it show on the next page reload without a restart.

The questions live in `app/questions.py` and are served at `GET /questions`. Each question maps to one existing API, and many questions share the same API. To add a question, add a line in `app/questions.py`; no API code changes are needed.

## Questions you can ask

Every section has several wordings that all call the same API.

| Section | Questions | API | Notes |
|---|---|---|---|
| Complaints | What complaint types are available? / What complaints can I raise? / Show available complaint categories. / What types of cleanliness issues can I report? / Which issues can I report? | `grievance_types`: `GET /api/ULB/GetGrievanceTypeListNew` | |
| Complaints | What is my complaint status? / Has my complaint been resolved? / Show my complaint status. / Is my complaint still pending? / What is the status of my latest complaint? | `grievance_status`: `GET /api/Grievance/checkGrievanceStatusByMobileNo` | Citizen-specific. Needs the logged-in citizen's mobile number. This page has no login, so the API is **not called**, and users cannot type a number in. |
| Garbage | Where are the garbage vehicles? / Where are the collection vehicles right now? / Show the current garbage vehicle locations. / Where is my garbage van? / Where is the nearest garbage van? / Which garbage vehicle is near me? / Is there a garbage vehicle near me? | `garbage_vehicles`: `GET /api/Citizen/Get/AllCurrentUser` | The API sends each vehicle's **live coordinates**. "Nearest" and "my van" questions ask the phone for its location and list vehicles nearest first with the distance (coordinates themselves are never shown). Vehicles are not assigned to houses, so "my van" shows the nearest ones with a note saying so. The exact field names are not in the API document yet (its captured response was empty), so `latitude`/`longitude`, `lat`/`lng`, `currentLat`/`currentLong` and similar are all accepted, as numbers or text. Answers are cached for only 10 seconds. |
| Toilets | Where can I find public toilets? / Show available public toilet locations. / How can I find a public toilet? / Show public toilets near me. / Where is the nearest public toilet? / Are there any public toilets nearby? | `toilets`: `GET /api/SmartCitizen/GetToiletLocationDetails` | "Near me" questions ask the browser for location and sort toilets by real distance using the API's `latitude`/`longitude`. Without location, all toilets are listed with a note. |
| Blood Donors | Show registered blood donors. / Find blood donors. / Are there registered blood donors? / Show available blood donors. / Find a donor for a particular blood group. | `blood_donors`: `GET /api/SmartCitizen/GetBloodDonorDetails` | Grouped by the API's `bD_BGType`. A typed question with a group (e.g. "Find O+ donors") filters by it. Only name, blood group and district are shown, never contact details. |
| My City | Tell me about the city / Tell me about my city. / Show my city information. / What information is available about my city? / Give me details about my city. | `city_info`: `GET /api/KnowYourCity/GetCityInfo` | |
| How To Reach | How can I reach the city? / How can I reach important places? / How do I reach the municipal office? / Show me how to reach important city locations. / How can I reach this city facility? | `how_to_reach`: `GET /api/KnowYourCity/GetHowToReach` | The API only has city-level travel info (road, train, air). Place-specific questions show a note saying so. |
| Areas | Which districts are covered? | `district_list`: `GET /api/ULB/GetDistrictList` | |
| Areas | Which zones are there? | `zone_list`: `GET /api/ULB/GetZoneList` | |

Answers:
- **API error:** shown as is, e.g. "Unable to retrieve the information right now (API returned HTTP 401)."
- **No data:** "No information was found."
- **Data:** formatted from the actual API response.

The API used is always shown under the answer.

Until the API key is configured, every question shows "API returned HTTP 401" (except complaint status, which is not called). To try the chatbot without the key, set `USE_DUMMY_DATA=true` in `.env`: every API is then answered from the made-up files in `data/dummy_api/`, and answers show a "Dummy data" badge.

## Registering a complaint or a blood donor in the chat

The chat can now register a complaint (`POST /api/Grievance/submit`) and register a blood donor (`POST /api/SmartCitizen/BloodDonorRegistration`), step by step (`app/flows.py`):

- **Complaint:** "I want to register a complaint", or tap **Register a complaint: ...** under a reported problem. The issue (`ComplaintTypeId`) is filled in from the problem described, or chosen from buttons; then a landmark (or Skip); then a summary with **Submit with photo / Submit without photo / Cancel**. The reply gives the complaint number and expected resolution time from the API response.
- **Blood donor:** "I want to register as a blood donor". Blood group (buttons), last donation date (date picker or "Never donated"), a summary, then **Register**. Age comes from the profile's date of birth; donors must be 18 to 65 and 90 days past their last donation (`DONOR_*` in `app/flows.py`: confirm these with the health department).
- **Identity comes from the login profile**, never from the chat: name, mobile, address, house ID, zone. In dummy mode this is the made-up `DEMO_PROFILE` in `app/mock_data.py`. In live mode registration replies that login is needed, until the server can verify the app's login token (the API document has no endpoint for that yet).
- **Nothing is submitted without the summary being confirmed.** "cancel" stops at any step. The same Submit sent twice files once.
- **Live submission is off** unless `ALLOW_LIVE_SUBMIT=true`, because a real submit files a real complaint. In dummy mode nothing is sent, the complaint number is made up, and the reply shows exactly what would be sent (`request_preview`).

API changes for the app: `/chat` replies during a registration carry `state` (send it back unchanged with the next message) and `input` (`choice` buttons, `text` prompt, `date` picker, or the final `confirm` with `photo_option`). "Submit with photo" goes to `POST /chat/photo` as multipart (`message`, `state`, `photo`; JPEG/PNG/WebP/HEIC up to 5 MB). Servers behind a load balancer must share `CHAT_STATE_SECRET`.

Open questions for the backend team: how the chatbot server verifies the app's login token; where `walletId`, `DistrictId`, `Pincode`, `ZoneId` and `WardId` come from (not in `GetCitizenById`); whether the photo is required; what `BD_LastBD_Date` should be for someone who never donated.

## Languages and voice input

**English, Bengali and Hindi.** The chat header has a language picker; inside the Android app, open the chat with `?embed=1&lang=bn` (or `hi`/`en`) to match the app's own language setting. `/chat` and `/chat/photo` take `lang`; without it, a question typed in Bengali or Hindi script is answered in that language.

- Questions are understood in Bengali and Hindi script as well as English and Hinglish (`synonyms.json` has the words; `app/rag.py` strips common Bengali endings).
- Replies, buttons and the Topics list are translated from `data/i18n/bn.json` and `data/i18n/hi.json`, keyed by the exact English text. A text without a translation is shown in English. `tests/test_i18n.py` fails if an answer template is untranslated or a `{placeholder}` is lost. **The translations were written for this project: have a native speaker review them before going live.**
- Names the API already sends in Bengali (`categoryNameMr`, `issueNameMr`, `districtNameMar`) are used in Bengali replies. Data the API sends only in English (toilet names, city info) stays English.
- Buttons send their English `value` and show `labels` in the citizen's language; chips send `suggestions` and show `suggestion_labels`.

**Voice input.** The mic in the text box turns speech into text in the box (in the chosen language: en-IN, bn-IN, hi-IN), to check before sending. In Chrome it uses the browser's speech recognition, which needs `https` or `localhost` (Chrome sends the audio to Google). Android WebView has no speech recognition, so inside the app the page calls `window.AndroidChat.startVoice(locale)`; the app runs Android's `SpeechRecognizer` and calls back `window.onVoiceResult(text)` (or `window.onVoiceError()`).

**Complaint photo: camera or gallery.** At the summary step there are two buttons: **Camera** (opens the camera) and **Gallery** (picks an existing photo). In the Android app's WebView, `onShowFileChooser` should open the camera when `fileChooserParams.isCaptureEnabled` is true, and the gallery otherwise.

## How the chatbot understands questions

The answer layer is in `app/rag.py`. Its knowledge is in two files in `data/rag/`. Editing them changes the chatbot's behaviour without a code change or a restart.

- `answer_guides.json`: each guide has example questions, the API it uses and how its answer reads. A typed question goes to the guide with the closest example. Synonyms, plurals, small spelling mistakes and run-together words ("whereismyvan", "howtoreach") are handled, and the same question always gets the same answer (no AI model is used). A guide can also have `notes_when`, a caveat shown only when the question says "near me" (`near_me`) or "my" (`personal`); `garbage_vehicles` uses it to explain that vehicles are not assigned to citizens.
- `synonyms.json`: other words citizens use for the same thing (English, Hinglish, Bengali). Misspellings do not need to be listed: a word one letter off ("toilit") or one that sounds the same with the vowels wrong ("gravince" → grievance) is corrected automatically. `test_every_known_word_survives_common_typos` checks that every word you add stays typo-tolerant.

Besides the API answers, the chatbot also handles:
- **Problem reports** such as "garbage not collected" or "the drain is blocked". The answer names the matching complaint issue and category from `grievance_types`, then lists all categories.
- **Things the app can't do yet** (login, payments, notifications, personal details, bookings). These get a direct reply and no API is called.
- **Submit features from the API document** (register as a blood donor, request blood from a donor, My City – My Idea, toilet feedback). These POST APIs need the app's login and walletId, so the chatbot does not call them: it tells the citizen where in the Citizen App to do it. Submitting a complaint is handled the same way through the complaint answers.
- **Garbage collection history of my house** ("When was my house last scanned?", "Show my garbage collection history"). There is **no API for this in the API document**, so `collection_history` in `app/api_registry.py` is a placeholder with no URL. With `USE_DUMMY_DATA=true` it answers from the made-up `data/dummy_api/collection_history.json` (marked "Placeholder data"); in live mode it says the feature is not available yet and calls nothing. When the backend team provides the real endpoint, set its `path` and check the response field names against the dummy file.
- **Greetings, thanks and "help"**, answered from `small_talk` in `answer_guides.json`.
- **Anything else** gets "Sorry, I didn't understand", with the closest questions suggested.

How it avoids wrong answers:
- **Trusted words only.** A match must rest on a word the chatbot is sure of. Words in `_weak_words` (`synonyms.json`) such as "time", "open" or "send" never match on their own, so "what time is it" is not answered as garbage collection time. A short word fixed by guessing ("rain" → train) also cannot match alone.
- **Off-topic questions.** A question naming a subject in `_off_topic_words` (weather, cricket, movies, shopping, politics...) and none of the app subjects in `_core_words` (garbage, toilet, complaint...) gets: "I'm the Citizen App help assistant, so I can only answer questions about this app and its services..." with suggested questions. So do meaningless messages ("asdfgh"). A typo of an app word ("toilt") gets "Did you mean..." instead.
- **Never-a-typo words.** `_not_typos` lists ordinary words that look like a typo of a known word but are not ("every" is not "never", "story" is not "stray").
- **Phrases.** A synonym with a space is a phrase: "not resolved" means pending, so "complaint not resolved" shows pending complaints.
- **Word endings.** "visited", "sweeping" and "raising" are understood as visit, sweep and raise.
- **"/" in issue names means "or"**: "Collector did not visit lane/house" fits a question about either.

**Accuracy benchmark.** `tests/benchmark_cases.py` holds about 290 realistic questions (typos, joined words, Hinglish, Bengali, off-topic) with the answer each should get. `tests/test_benchmark.py` fails if accuracy drops below 95%; run `python -m tests.test_benchmark` for a report of every wrong answer.

When a citizen's wording is misunderstood, add it as an example (or add a synonym), then add the question to `tests/benchmark_cases.py`.

## Additional read-only APIs (API layer only)

These come from the supplied *West Bengal Citizen App API Integration Documentation*. They are in `app/api_registry.py` and callable with `call_api(name, params)`. They are **not wired into the chat yet**: `/chat` does not route questions to them.

### district_list
- **Endpoint:** `https://wbgrievanceapi.ictsbmwb.com/api/ULB/GetDistrictList`
- **Method:** GET
- **Required parameters:** none
- **Required headers:** none documented
- **Expected response:** `{ code, status, message, districtList: [ { disid, districtName, districtNameMar } ] }`
- **Possible questions:** Which districts are covered? / Is Kolkata in the list? / Show all districts.

### ulb_list
- **Endpoint:** `https://wbgrievanceapi.ictsbmwb.com/api/ULB/GetULBList`
- **Method:** GET
- **Required parameters:** `disid` (integer, query): district ID from `district_list`
- **Required headers:** none documented
- **Expected response:** `{ code, status, message, ulbList: [ { appid, ulbName, ulbNameMar } ] }`
- **Possible questions:** Which municipalities are in Kolkata district? / Show ULBs in my district.

### zone_list
- **Endpoint:** `https://wbgrievanceapi.ictsbmwb.com/api/ULB/GetZoneList`
- **Method:** GET
- **Required parameters:** `appid` (integer, query), set to `1`
- **Required headers:** none documented
- **Expected response:** records with `zoneId`, `zoneName`. **Requires confirmation:** the document shows these fields only as a table, not the JSON wrapper.
- **Possible questions:** Which zones are there? / Show the zone list.

### citizen_details
- **Endpoint:** `https://wbrewardapi.ictsbmwb.com/api/Account/GetCitizenById`
- **Method:** GET
- **Required parameters:** `Id` (integer, query): the citizen's ID
- **Required headers:** `AppId: 1`, taken from the document's integration note for Reward API GET endpoints
- **Expected response:** `{ code, status, message, citizen: { name, mobile, email, dob, gender, houseId, address, wardName, zoneName, areaName, ulbName } }`
- **Possible questions:** What is my House ID? / What is my registered address? / Which ULB am I under? / Show my citizen details.
- **Note:** this returns personal data. The caller must supply the logged-in citizen's own `Id`; never take it from free text.

### Checked and not added

| Requested API | Result |
|---|---|
| Notifications | Not in the API document |
| SWM user charges / payment | Not in the API document |
| House-wise garbage collection / history | Not in the API document |
| VBD information / status | Not in the API document |
| My City My Idea | Documented only as `POST SmartCitizen/MyCityMyIdea` (submit an idea). This is a write action, so it is excluded. |
| Blood donor registration, blood request, toilet feedback, grievance submit | Write actions, so excluded |

### Test status

"Mock-tested" means `tests/test_api_client.py` checks the URL, method, headers, parameters, the document's sample response, an empty response, and HTTP, network and non-JSON errors against a mocked HTTP layer. **No API in this project has been tested against the live server.** Every live request, including made-up paths, returns `401 API Key is missing` (checked 2026-11-26).

| API | Citizen Questions | Status |
|---|---|---|
| citizen_details | What is my House ID? | Mock-tested; **not tested live** (401, API key needed) |
| district_list | Which districts are covered? | Mock-tested; **not tested live** (401, API key needed) |
| ulb_list | Which municipalities are in my district? | Mock-tested; **not tested live** (401, API key needed) |
| zone_list | Which zones are there? | Mock-tested; **not tested live** (401, API key needed; JSON shape unconfirmed) |
| notifications | Show my notifications | Not available: not documented |
| SWM charges | What is my pending charge? | Not available: not documented |
| collection history | When was my garbage collected? | Placeholder: dummy data only; not documented, no live API |
| VBD | What is VBD? / VBD status | Not available: not documented |

Run the tests:

```powershell
cd D:\ChatBot\Citizen_Chat_Bot\chatbot
python -m pip install -r requirements.txt
python -m pytest tests -q
```

## API access note

**Requires backend confirmation:** the supplied API document does not describe the API key/authentication mechanism. Live API requests returned HTTP 401 because an API key was not provided, but the required key/header is not documented. Responses will work once the API owner confirms the required access configuration.
