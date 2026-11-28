# Citizen App Help

## Run it

```powershell
cd D:\ChatBot\Citizen_Chat_Bot\chatbot
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/`. The page lists every question the chatbot can answer, grouped by topic. Tap a question to see its answer and the API that produced it. You can also type your own question.

The questions live in `app/questions.py` and are served at `GET /questions`. Each question maps to one existing API, and many questions share the same API. To add a question, add a line in `app/questions.py`; no API code changes are needed.

## Questions you can ask

Every section has several wordings that all call the same API.

| Section | Questions | API | Notes |
|---|---|---|---|
| Complaints | What complaint types are available? / What complaints can I raise? / Show available complaint categories. / What types of cleanliness issues can I report? / Which issues can I report? | `grievance_types`: `GET /api/ULB/GetGrievanceTypeListNew` | |
| Complaints | What is my complaint status? / Has my complaint been resolved? / Show my complaint status. / Is my complaint still pending? / What is the status of my latest complaint? | `grievance_status`: `GET /api/Grievance/checkGrievanceStatusByMobileNo` | Citizen-specific. Needs the logged-in citizen's mobile number. This page has no login, so the API is **not called**, and users cannot type a number in. |
| Garbage | Where are the garbage vehicles? / Where are the collection vehicles right now? / Show the current garbage vehicle locations. / Where is my garbage van? / Where is the nearest garbage van? / Which garbage vehicle is near me? / Is there a garbage vehicle near me? | `garbage_vehicles`: `GET /api/Citizen/Get/AllCurrentUser` | Vehicles are not assigned to citizens. Nearest-vehicle is **not calculated**: the vehicle data format (including any coordinates) is not documented. "My/near me" questions show a note saying so. |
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

## How the chatbot understands questions

The answer layer is in `app/rag.py`. Its knowledge is in two files in `data/rag/`. Editing them changes the chatbot's behaviour without a code change or a restart.

- `answer_guides.json`: each guide has example questions, the API it uses and how its answer reads. A typed question goes to the guide with the closest example. Synonyms, plurals and small spelling mistakes are handled, and the same question always gets the same answer (no AI model is used).
- `synonyms.json`: other words citizens use for the same thing (English, Hinglish, Bengali, common misspellings).

Besides the API answers, the chatbot also handles:
- **Problem reports** such as "garbage not collected" or "the drain is blocked". The answer names the matching complaint issue and category from `grievance_types`, then lists all categories.
- **Things the app can't do yet** (login, payments, notifications, collection history, personal details, bookings). These get a direct reply and no API is called.
- **Greetings, thanks and "help"**, answered from `small_talk` in `answer_guides.json`.
- **Anything else** gets "Sorry, I didn't understand", with the closest questions suggested.

When a citizen's wording is misunderstood, add it as an example (or add a synonym), then add it to `CASES` in `tests/test_rag.py`.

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
| collection history | When was my garbage collected? | Not available: not documented |
| VBD | What is VBD? / VBD status | Not available: not documented |

Run the tests:

```powershell
cd D:\ChatBot\Citizen_Chat_Bot\chatbot
python -m pip install -r requirements.txt
python -m pytest tests -q
```

## API access note

**Requires backend confirmation:** the supplied API document does not describe the API key/authentication mechanism. Live API requests returned HTTP 401 because an API key was not provided, but the required key/header is not documented. Responses will work once the API owner confirms the required access configuration.
