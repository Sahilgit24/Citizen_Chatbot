import os
from typing import Any

import httpx
from dotenv import load_dotenv

from .api_registry import BASE_URLS, APIS

load_dotenv()


async def call_api(api_name: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    api = APIS[api_name]
    base_url = (
        BASE_URLS["grievance"]
        if api_name in {"grievance_types", "grievance_status", "district_list", "ulb_list", "zone_list"}
        else BASE_URLS["reward"]
    )

    request_params = dict(api["params"] or {})
    if params:
        request_params.update(params)

    timeout = float(os.getenv("CITIZEN_API_TIMEOUT_SECONDS", "15"))
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.request(
            api["method"],
            f"{base_url}{api['path']}",
            params=request_params or None,
            headers=api["headers"],
        )
        response.raise_for_status()
        return response.json()
