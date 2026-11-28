BASE_URLS = {
    "reward": "https://wbrewardapi.ictsbmwb.com",
    "grievance": "https://wbgrievanceapi.ictsbmwb.com",
}

APIS = {
    "garbage_vehicles": {
        "method": "GET",
        "path": "/api/Citizen/Get/AllCurrentUser",
        "params": {"AppId": 1},
        "headers": {"AppId": "1"},
    },
    "grievance_types": {
        "method": "GET",
        "path": "/api/ULB/GetGrievanceTypeListNew",
        "params": None,
        "headers": None,
    },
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
}
