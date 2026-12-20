"""HTTP client for communicating with the FastAPI backend."""

import os
from typing import Any, Optional
import httpx

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000/api/v1").rstrip("/")


class APIClient:
    """Thin wrapper around httpx.Client with JWT bearer authentication."""

    def __init__(self, token: Optional[str] = None):
        self.token = token

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def request(
        self,
        method: str,
        path: str,
        json_data: Optional[dict[str, Any]] = None,
        params: Optional[dict[str, Any]] = None,
        files: Optional[dict[str, Any]] = None,
    ) -> tuple[bool, Any]:
        url = f"{API_BASE_URL}{path}"
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.request(
                    method=method,
                    url=url,
                    headers=self._headers(),
                    json=json_data,
                    params=params,
                    files=files,
                )
            if resp.status_code >= 400:
                detail = resp.json().get("detail", resp.text) if resp.text else resp.reason_phrase
                return False, detail
            return True, resp.json() if resp.text else {}
        except Exception as exc:
            return False, f"Backend connection error: {exc}"
