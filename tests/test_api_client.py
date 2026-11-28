"""API-layer tests for the additional read-only APIs.

HTTP is mocked: the live department APIs currently return 401 "API Key is missing"
for every request, so these tests prove the request we build and how responses
and errors are handled, not that the live API accepts it.

Sample payloads are copied from the API document.
"""
import asyncio

import httpx
import pytest

from app import api_client

GRIEVANCE = "https://wbgrievanceapi.ictsbmwb.com"
REWARD = "https://wbrewardapi.ictsbmwb.com"

DISTRICT_SAMPLE = {
    "code": 200, "status": "Success", "message": "District List fetched successfully",
    "districtList": [{"disid": 1, "districtName": "Kolkata", "districtNameMar": "কলকাতা"}],
}
ULB_SAMPLE = {
    "code": 200, "status": "Success", "message": "ULB List Get Successfully",
    "ulbList": [{"appid": 1, "ulbName": "West Bengal Testing ULB", "ulbNameMar": "x"}],
}
# The document shows zone data only as a table (zoneId, zoneName), not the JSON
# wrapper, so this payload shape is an assumption for the test only.
ZONE_SAMPLE = [{"zoneId": 1, "zoneName": "North 24 Parganas"}]
CITIZEN_SAMPLE = {
    "code": 200, "status": "Success", "message": "Citizen Details Found",
    "citizen": {
        "name": "<citizen_name>", "mobile": "<mobile_number>", "email": "<email>",
        "dob": "DD-MM-YYYY", "gender": "M", "houseId": "<house_id>",
        "address": "<address>", "wardName": None, "zoneName": None,
        "areaName": "<area_name>", "ulbName": "West Bengal Testing ULB",
    },
}

# name, extra params from caller, expected URL, expected query, expected AppId header, sample
CASES = [
    ("district_list", None, f"{GRIEVANCE}/api/ULB/GetDistrictList", {}, None, DISTRICT_SAMPLE),
    ("ulb_list", {"disid": 1}, f"{GRIEVANCE}/api/ULB/GetULBList", {"disid": "1"}, None, ULB_SAMPLE),
    ("zone_list", None, f"{GRIEVANCE}/api/ULB/GetZoneList", {"appid": "1"}, None, ZONE_SAMPLE),
    ("citizen_details", {"Id": 5}, f"{REWARD}/api/Account/GetCitizenById", {"Id": "5"}, "1", CITIZEN_SAMPLE),
]
IDS = [c[0] for c in CASES]


def mock_http(monkeypatch, handler):
    """Route every httpx.AsyncClient created in api_client through `handler`."""
    real_client = httpx.AsyncClient
    seen = []

    def wrapped(request):
        seen.append(request)
        return handler(request)

    monkeypatch.setattr(
        api_client.httpx, "AsyncClient",
        lambda **kw: real_client(transport=httpx.MockTransport(wrapped), **kw),
    )
    return seen


def call(name, params=None):
    return asyncio.run(api_client.call_api(name, params))


# 1-4: API can be called, correct URL/method, headers, params, response returned
@pytest.mark.parametrize("name,params,url,query,app_id,sample", CASES, ids=IDS)
def test_request_and_response(monkeypatch, name, params, url, query, app_id, sample):
    seen = mock_http(monkeypatch, lambda r: httpx.Response(200, json=sample))

    result = call(name, params)

    assert len(seen) == 1
    req = seen[0]
    assert req.method == "GET"
    assert str(req.url).split("?")[0] == url
    assert dict(req.url.params) == query
    assert req.headers.get("AppId") == app_id
    assert result == sample


# 5: empty response is returned without error (callers decide the "no data" answer)
@pytest.mark.parametrize(
    "name,params,empty",
    [
        ("district_list", None, {"code": 200, "status": "Success", "districtList": []}),
        ("ulb_list", {"disid": 1}, {"code": 200, "status": "Success", "ulbList": []}),
        ("zone_list", None, []),
        ("citizen_details", {"Id": 5}, {"code": 200, "status": "Success", "citizen": None}),
    ],
    ids=IDS,
)
def test_empty_response(monkeypatch, name, params, empty):
    mock_http(monkeypatch, lambda r: httpx.Response(200, json=empty))
    assert call(name, params) == empty


# 6: errors raise the exceptions that chat.py already catches
@pytest.mark.parametrize("name,params", [(c[0], c[1]) for c in CASES], ids=IDS)
def test_http_error(monkeypatch, name, params):
    body = {"code": 401, "status": "error", "message": "Api Key was not provided"}
    mock_http(monkeypatch, lambda r: httpx.Response(401, json=body))
    with pytest.raises(httpx.HTTPStatusError):
        call(name, params)


@pytest.mark.parametrize("name,params", [(c[0], c[1]) for c in CASES], ids=IDS)
def test_network_error(monkeypatch, name, params):
    def fail(request):
        raise httpx.ConnectError("connection refused", request=request)

    mock_http(monkeypatch, fail)
    with pytest.raises(httpx.RequestError):
        call(name, params)


@pytest.mark.parametrize("name,params", [(c[0], c[1]) for c in CASES], ids=IDS)
def test_non_json_response(monkeypatch, name, params):
    mock_http(monkeypatch, lambda r: httpx.Response(200, text="API Key is missing"))
    with pytest.raises(ValueError):
        call(name, params)
