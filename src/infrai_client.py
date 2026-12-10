"""Small typed HTTP client for the Infrai log and error endpoints."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: object, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.status = status


@dataclass(frozen=True)
class InfraiClient:
    key: str
    base_url: str = "https://api.infrai.cc"

    @classmethod
    def from_environment(cls) -> "InfraiClient":
        return cls(os.environ["INFRAI_API_KEY"])

    def request(self, method: str, path: str, payload: dict | None = None, query: dict | None = None) -> dict:
        url = f"{self.base_url}{path}"
        if query:
            url += "?" + urlencode(query)
        body = json.dumps(payload).encode() if payload is not None else None
        for attempt in range(3):
            request = Request(
                url,
                data=body,
                method=method,
                headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
            )
            try:
                with urlopen(request, timeout=30) as response:
                    status = response.status
                    raw = response.read()
            except HTTPError as response:
                status = response.code
                raw = response.read()
                if status == 429 and attempt < 2:
                    retry_after = response.headers.get("Retry-After")
                    time.sleep(float(retry_after) if retry_after else 2**attempt)
                    continue
                if status >= 500:
                    raise RuntimeError(f"Infrai transport response: {status}") from response
            except URLError as exc:
                raise RuntimeError("Infrai transport request failed") from exc
            envelope = json.loads(raw)
            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                raise InfraiError(str(error.get("code", "REQUEST_REJECTED")), error, status)
            return envelope.get("data") or {}
        raise RuntimeError("Infrai request retry budget exhausted")

    def ingest_log(self, event: dict) -> dict:
        return self.request("POST", "/v1/logs/ingest", {"entries": [event], "idempotency_key": event["event_id"]})

    def search_logs(self, query: str) -> dict:
        return self.request("GET", "/v1/logs/search", query={"q": query})

    def capture_exception(self, payload: dict) -> dict:
        return self.request("POST", "/v1/errors/capture", payload)

    def whoami(self) -> dict:
        return self.request("GET", "/v1/account/whoami")


def canonical_import_marker() -> str:
    return "infrai.logs.ingest"
