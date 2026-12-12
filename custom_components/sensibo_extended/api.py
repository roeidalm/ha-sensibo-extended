"""Small asynchronous Sensibo client. No credential-bearing URLs or automatic writes retries."""

from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import quote

import aiohttp

from .const import API_ROOT


class SensiboError(Exception):
    """A safe error containing no response bodies, headers or URLs."""


class AuthenticationError(SensiboError):
    """Credentials need to be renewed."""


class FeatureUnavailable(SensiboError):
    """The account or endpoint does not offer a feature."""


class UncertainCommand(SensiboError):
    """A write may have reached the device; refresh before trying again."""


class RateLimited(SensiboError):
    """Server-directed retry time."""

    def __init__(self, retry_after: float = 60) -> None:
        self.retry_after = max(1, retry_after)
        super().__init__(f"Sensibo is busy. Retry after {self.retry_after:.0f} seconds")


def retry_seconds(value: str | None) -> float:
    """Support both HTTP Retry-After formats."""
    if not value:
        return 60
    try:
        return max(1, float(value))
    except ValueError:
        try:
            return max(1, (parsedate_to_datetime(value) - datetime.now(UTC)).total_seconds())
        except TypeError, ValueError:
            return 60


def identifier(value: str) -> str:
    return quote(str(value), safe="")


class SensiboClient:
    def __init__(
        self, session: aiohttp.ClientSession, api_key: str = "", cookies: dict | None = None, base_url: str = API_ROOT
    ) -> None:
        self.session = session
        self.api_key = api_key
        self.cookies = dict(cookies or {})
        self.read_only = False
        self.base_url = base_url.rstrip("/")
        self.retry_at = 0.0

    @property
    def headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json", "Accept-Encoding": "gzip", "Content-Type": "application/json"}
        if self.api_key:
            headers["X-Api-Key"] = self.api_key
        if self.cookies.get("csrftoken"):
            headers["X-CSRFToken"] = self.cookies["csrftoken"]
            headers["Referer"] = "https://home.sensibo.com/"
        return headers

    async def request(self, method: str, path: str, data: dict | None = None, params: dict | None = None) -> Any:
        if self.read_only and method != "GET":
            raise FeatureUnavailable("This connection is in observation mode. Device changes are disabled")
        if time.monotonic() < self.retry_at:
            raise RateLimited(self.retry_at - time.monotonic())
        try:
            async with self.session.request(
                method,
                self.base_url + path,
                json=data,
                params=params,
                headers=self.headers,
                cookies=self.cookies,
                timeout=aiohttp.ClientTimeout(total=30),
                allow_redirects=False,
            ) as response:
                if response.status in (429, 503):
                    delay = retry_seconds(response.headers.get("Retry-After"))
                    self.retry_at = time.monotonic() + delay
                    raise RateLimited(delay)
                if response.status == 401 or (response.status == 403 and path in {"/v1/users/me", "/v2/users/me/pods"}):
                    raise AuthenticationError("Sign in to Sensibo again")
                if response.status in (403, 404, 405):
                    raise FeatureUnavailable("This feature is not available for this account or device")
                if response.status >= 500:
                    if method != "GET":
                        raise UncertainCommand("Sensibo did not confirm the command. Refresh before retrying")
                    raise SensiboError("Sensibo is temporarily unavailable")
                if response.status == 204:
                    return None
                body = await response.json(content_type=None)
                if response.status >= 400 or (isinstance(body, dict) and body.get("status") not in (None, "success")):
                    reason = str(body.get("reason", "")) if isinstance(body, dict) else ""
                    if reason in {"login_required", "InvalidApiKey", "AuthenticationRequired"}:
                        raise AuthenticationError("Sign in to Sensibo again")
                    if reason in {"SubscriptionRequired", "PremiumRequired", "NotAllowed"}:
                        raise FeatureUnavailable("The account does not have access to this feature")
                    raise SensiboError("Sensibo could not complete this request")
                result = body.get("result", body) if isinstance(body, dict) else body
                if method != "GET" and result is False:
                    raise SensiboError("Sensibo did not confirm this operation")
                return result
        except (aiohttp.ClientError, TimeoutError, ValueError) as error:
            if method != "GET":
                raise UncertainCommand("Connection interrupted. Refresh before retrying the command") from error
            raise SensiboError("Could not connect to Sensibo") from error

    async def login(self, username: str, password: str) -> dict:
        """The password is never retained on this client."""
        async with self.session.post(
            self.base_url + "/v1/sessions",
            json={"username": username, "password": password},
            timeout=aiohttp.ClientTimeout(total=30),
            allow_redirects=False,
        ) as response:
            if response.status != 200:
                raise AuthenticationError("Could not sign in to Sensibo")
            self.cookies = {k: v.value for k, v in response.cookies.items() if k in {"sessionid", "csrftoken"}}
            if not self.cookies.get("sessionid"):
                raise AuthenticationError("Sensibo did not create a session")
            return await response.json()

    async def devices(self) -> list[dict]:
        devices = await self.request("GET", "/v2/users/me/pods", params={"fields": "*"})
        if not isinstance(devices, list) or any(not isinstance(device, dict) or not device.get("id") for device in devices):
            raise SensiboError("Sensibo returned an incomplete device list")
        return devices

    async def me(self) -> dict:
        return await self.request("GET", "/v1/users/me")

    async def device(self, device_id: str) -> dict:
        return await self.request("GET", f"/v2/pods/{identifier(device_id)}", params={"fields": "*"})

    async def set_state(self, device_id: str, state: dict) -> Any:
        return await self.request("POST", f"/v2/pods/{identifier(device_id)}/acStates", {"acState": state})

    async def assume_state(self, device_id: str, on: bool) -> Any:
        return await self.request(
            "PATCH", f"/v2/pods/{identifier(device_id)}/acStates/on", {"newValue": on, "reason": "StateCorrectionByUser"}
        )

    async def reset_filter(self, device_id: str) -> Any:
        return await self.request("DELETE", f"/v2/pods/{identifier(device_id)}/cleanFiltersNotification")

    async def calibration(self, device_id: str, key: str, value: float) -> Any:
        return await self.request("POST", f"/v2/pods/{identifier(device_id)}/calibration/", {key: value})

    async def timer(self, device_id: str, minutes: int | None, state: dict | None = None) -> Any:
        path = f"/v1/pods/{identifier(device_id)}/timer/"
        if minutes is None:
            return await self.request("DELETE", path)
        return await self.request("PUT", path, {"minutesFromNow": minutes, "acState": state or {"on": False}})

    async def cloud_react(self, device_id: str, config: dict) -> Any:
        return await self.request("POST", f"/v2/pods/{identifier(device_id)}/smartmode/", config)

    async def enable_cloud_react(self, device_id: str, enabled: bool) -> Any:
        return await self.request("PUT", f"/v2/pods/{identifier(device_id)}/smartmode/", {"enabled": enabled})

    async def cloud_schedules(
        self, device_id: str, schedule: dict | None = None, schedule_id: str | None = None, delete: bool = False
    ) -> Any:
        path = f"/v1/pods/{identifier(device_id)}/schedules/"
        if schedule_id:
            path += identifier(schedule_id) + "/"
        return await self.request("DELETE" if delete else "PUT" if schedule_id else "POST" if schedule else "GET", path, schedule)

    async def catalog(self) -> dict:
        return await self.request("GET", "/v2/acModels")

    async def remote_alternatives(self, device_id: str) -> list[dict]:
        return await self.request("GET", f"/v2/pods/{identifier(device_id)}/remoteAlternatives")

    async def set_remote(self, device_id: str, profile: str) -> Any:
        """Select a catalog model; the wizard refreshes capabilities and verifies it.

        Contract: colin-stubbs/sensibo-stuff test.sh (PUT pod, acModel).
        This call does not itself send an AC state or retry an uncertain write.
        """
        if not isinstance(profile, str) or not profile.strip() or len(profile) > 200:
            raise ValueError("Choose a remote profile from the catalog")
        return await self.request("PUT", f"/v2/pods/{identifier(device_id)}", {"acModel": profile})

    async def remote_detection(self, device_id: str, operation: str, transaction: dict | None) -> dict:
        """Recognition contracts recovered from Sensibo 3.8.20 (see docs/protocols.md).

        Starting recognition may select a model in Sensibo, but sends no AC-state
        test. There is no verified cloud cancellation endpoint; the coordinator
        retains recovery until the session reports it has stopped.
        """
        if operation == "remote_detect_start":
            result = await self.request("POST", f"/v1/pods/{identifier(device_id)}/remote")
            session_id = result.get("id") if isinstance(result, dict) else None
            if type(session_id) not in (str, int) or not str(session_id) or len(str(session_id)) > 200:
                raise UncertainCommand("Sensibo did not return a recognition session. Do not start another detection")
            return {"recognition_id": str(session_id)}
        if operation != "remote_detect_poll" or not transaction or not transaction.get("recognition_id"):
            raise ValueError("Start remote recognition before checking its status")
        result = await self.request(
            "GET", f"/v2/pods/{identifier(device_id)}/remoteRecognitionSessions/{identifier(transaction['recognition_id'])}"
        )
        if not isinstance(result, dict) or any(type(result.get(k)) is not bool for k in ("remoteFound", "isRunning")):
            raise SensiboError("Sensibo returned incomplete recognition status")
        count = result.get("signalCount")
        if count is not None and (type(count) is not int or count < 0):
            raise SensiboError("Sensibo returned an invalid signal count")
        return {"remote_found": result["remoteFound"], "is_running": result["isRunning"], "signal_count": count}

    async def history(self, device_id: str, days: int = 7) -> dict:
        return await self.request("GET", f"/v2/pods/{identifier(device_id)}/historicalMeasurements", params={"days": days})

    async def events(self, device_id: str, days: int = 7) -> list[dict]:
        return await self.request("GET", f"/v2/pods/{identifier(device_id)}/events", params={"days_backwards": days})

    async def stream(self) -> AsyncIterator[tuple[str, dict]]:
        """SSE, including multi-line events, with a heartbeat deadline."""
        if time.monotonic() < self.retry_at:
            raise RateLimited(self.retry_at - time.monotonic())
        async with self.session.get(
            self.base_url + "/v2/stream",
            headers=self.headers,
            cookies=self.cookies,
            timeout=aiohttp.ClientTimeout(total=None, sock_read=250),
            allow_redirects=False,
        ) as response:
            if response.status in (429, 503):
                delay = retry_seconds(response.headers.get("Retry-After"))
                self.retry_at = time.monotonic() + delay
                raise RateLimited(delay)
            if response.status in (401, 403):
                raise AuthenticationError("Sign in to Sensibo again")
            if response.status != 200:
                raise SensiboError("Live updates are temporarily unavailable")
            event, data = "message", []
            while line_bytes := await response.content.readline():
                line = line_bytes.decode("utf-8").rstrip("\r\n")
                if len(line) > 262144:
                    raise SensiboError("Unexpected live update size")
                if not line:
                    if data:
                        try:
                            yield event, json.loads("\n".join(data))
                        except ValueError:
                            pass
                    event, data = "message", []
                elif line.startswith("event:"):
                    event = line[6:].strip()
                elif line.startswith("data:"):
                    data.append(line[5:].lstrip())
                elif line.startswith(":"):
                    yield "heartbeat", {}
                if len(data) > 1024:
                    raise SensiboError("Unexpected live update size")
        raise SensiboError("Live update connection closed")
