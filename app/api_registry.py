BASE_URLS = {
    "reward": "https://wbrewardapi.ictsbmwb.com",
    "grievance": "https://wbgrievanceapi.ictsbmwb.com",
}

APIS = {
    # API doc section 3. AppId goes in the query here, so (per the doc's integration
    # note) no AppId header. "data" holds the vehicles with their live coordinates; the
    # doc's captured response was empty (no vehicle out at the time), so the exact field
    # names are pending. The chatbot accepts latitude/longitude, lat/lng and similar.
    "garbage_vehicles": {
        "method": "GET",
        "path": "/api/Citizen/Get/AllCurrentUser",
        "params": {"AppId": 1},
        "headers": None,
    },
    "grievance_types": {
        "method": "GET",
        "path": "/api/ULB/GetGrievanceTypeListNew",
        "params": None,
        "headers": None,
    },
    # API doc section 4.3. Caller must pass {"mobileNo": <logged-in citizen's mobile>}.
    # The response body is not in the doc (pending backend confirmation).
    "grievance_status": {
        "method": "GET",
        "path": "/api/Grievance/checkGrievanceStatusByMobileNo",
        "params": None,
        "headers": None,
    },
    "toilets": {
        "method": "GET",
        "path": "/api/SmartCitizen/GetToiletLocationDetails",
        "params": None,
        "headers": {"AppId": "1"},
    },
    "blood_donors": {
        "method": "GET",
        "path": "/api/SmartCitizen/GetBloodDonorDetails",
        "params": None,
        "headers": {"AppId": "1"},
    },
    "city_info": {
        "method": "GET",
        "path": "/api/KnowYourCity/GetCityInfo",
        "params": None,
        "headers": {"AppId": "1"},
    },
    "how_to_reach": {
        "method": "GET",
        "path": "/api/KnowYourCity/GetHowToReach",
        "params": None,
        "headers": {"AppId": "1"},
    },
    # --- Additional documented read-only APIs (API doc sections 4.1 A, B, D, E) ---
    # Grievance API host. The document lists no headers for these.
    "district_list": {
        "method": "GET",
        "path": "/api/ULB/GetDistrictList",
        "params": None,
        "headers": None,
    },
    # Caller must pass {"disid": <district id>}.
    "ulb_list": {
        "method": "GET",
        "path": "/api/ULB/GetULBList",
        "params": None,
        "headers": None,
    },
    "zone_list": {
        "method": "GET",
        "path": "/api/ULB/GetZoneList",
        "params": {"appid": 1},
        "headers": None,
    },
    # Reward API host. Caller must pass {"Id": <citizen id>}.
    # AppId header per the document's integration note for Reward API GET endpoints.
    "citizen_details": {
        "method": "GET",
        "path": "/api/Account/GetCitizenById",
        "params": None,
        "headers": {"AppId": "1"},
    },
    # NOT in the API document: a placeholder so "when was my garbage collected?" can be
    # demoed with dummy data (data/dummy_api/collection_history.json). path is None until
    # the backend team provides the real house-scan / collection-history endpoint; until
    # then live mode replies that it is not available and calls nothing.
    # --- Submit APIs (API doc 4.2 and 6.1). Used only by the registration flows in
    # app/flows.py, after the citizen confirms. Never cached, never retried.
    # multipart/form-data with an optional imageFile.
    "grievance_submit": {
        "method": "POST",
        "path": "/api/Grievance/submit",
        "params": None,
        "headers": None,
    },
    # JSON body; Reward API, so the AppId header.
    "blood_donor_registration": {
        "method": "POST",
        "path": "/api/SmartCitizen/BloodDonorRegistration",
        "params": None,
        "headers": {"AppId": "1"},
    },
    "collection_history": {
        "method": "GET",
        "path": None,
        "params": None,
        "headers": None,
    },
}
