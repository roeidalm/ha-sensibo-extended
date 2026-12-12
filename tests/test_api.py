"""Real local HTTP tests; no network access to Sensibo."""

import aiohttp
import pytest
from aiohttp import web

from custom_components.sensibo_extended.api import (
    AuthenticationError,
    FeatureUnavailable,
    RateLimited,
    SensiboClient,
    SensiboError,
    UncertainCommand,
    retry_seconds,
)


@pytest.fixture
async def cloud(aiohttp_server):
    state = {"status": 200, "body": {"status": "success", "result": []}, "requests": [], "headers": {}}

    async def handler(request):
        state["requests"].append(
            {
                "method": request.method,
                "url": str(request.rel_url),
                "headers": dict(request.headers),
                "body": await request.text(),
            }
        )
        if state.get("disconnect"):
            request.transport.close()
            return web.Response()
        return web.json_response(state["body"], status=state["status"], headers=state["headers"])

    app = web.Application()
    app.router.add_route("*", "/{path:.*}", handler)
    server = await aiohttp_server(app)
    state["root"] = str(server.make_url("")).rstrip("/")
    return state


async def test_key_in_header_not_url(cloud):
    async with aiohttp.ClientSession() as session:
        client = SensiboClient(session, "example-secret", base_url=cloud["root"])
        assert await client.devices() == []
        request = cloud["requests"][0]
        assert request["headers"]["X-Api-Key"] == "example-secret"
        assert "example-secret" not in request["url"]
        assert "fields=*" in request["url"]


@pytest.mark.parametrize(
    ("status", "exception"),
    [(401, AuthenticationError), (403, AuthenticationError), (404, FeatureUnavailable), (429, RateLimited), (503, RateLimited)],
)
async def test_http_errors(cloud, status, exception):
    cloud.update(status=status, body={"password": "never show this"}, headers={"Retry-After": "120"})
    async with aiohttp.ClientSession() as session:
        client = SensiboClient(session, "example-secret", base_url=cloud["root"])
        with pytest.raises(exception) as error:
            await client.me()
        assert "never show" not in str(error.value)
        assert "example-secret" not in str(error.value)
        if status in {429, 503}:
            with pytest.raises(RateLimited):
                await client.me()
            assert len(cloud["requests"]) == 1


async def test_write_not_retried_when_response_lost(cloud):
    cloud["disconnect"] = True
    async with aiohttp.ClientSession() as session:
        client = SensiboClient(session, base_url=cloud["root"])
        with pytest.raises(UncertainCommand):
            await client.set_state("example-device", {"on": True})
        assert len(cloud["requests"]) == 1


async def test_subscription_rejection_is_not_retried_with_other_auth(cloud):
    cloud["body"] = {"status": "error", "reason": "SubscriptionRequired"}
    async with aiohttp.ClientSession() as session:
        client = SensiboClient(session, "example-secret", {"sessionid": "example-cookie"}, base_url=cloud["root"])
        with pytest.raises(FeatureUnavailable):
            await client.me()
        assert len(cloud["requests"]) == 1


async def test_stream_multiline_and_heartbeat(aiohttp_server):
    async def stream(_request):
        return web.Response(
            text='event: hello\ndata: {"version":1}\n\n: heartbeat\n\nevent: changed\ndata: {"id":"example-device",\ndata: "fields":["acState"]}\n\n',
            content_type="text/event-stream",
        )

    app = web.Application()
    app.router.add_get("/v2/stream", stream)
    server = await aiohttp_server(app)
    async with aiohttp.ClientSession() as session:
        client = SensiboClient(session, base_url=str(server.make_url("")).rstrip("/"))
        events = []
        with pytest.raises(SensiboError):
            async for event in client.stream():
                events.append(event)
        assert [x[0] for x in events] == ["hello", "heartbeat", "changed"]
        assert events[-1][1]["id"] == "example-device"


def test_retry_after_formats():
    assert retry_seconds("120") == 120
    assert retry_seconds("invalid") == 60
    assert retry_seconds("Fri, 01 Jan 2021 00:00:00 GMT") == 1


async def test_filter_reset_method(cloud):
    cloud["body"] = {"status": "success", "result": True}
    async with aiohttp.ClientSession() as session:
        client = SensiboClient(session, base_url=cloud["root"])
        assert await client.reset_filter("example-device") is True
        assert cloud["requests"][0]["method"] == "DELETE"
        assert cloud["requests"][0]["url"].endswith("/cleanFiltersNotification")


async def test_remote_model_contract_and_read_only_guard(cloud):
    cloud["body"] = {"status": "success", "result": True}
    async with aiohttp.ClientSession() as session:
        client = SensiboClient(session, base_url=cloud["root"])
        assert await client.set_remote("example-device", "Example Profile") is True
        request = cloud["requests"][0]
        assert request["method"] == "PUT"
        assert request["url"] == "/v2/pods/example-device"
        import json

        assert json.loads(request["body"]) == {"acModel": "Example Profile"}
        client.read_only = True
        with pytest.raises(FeatureUnavailable, match="observation mode"):
            await client.set_remote("example-device", "Alternate")
        assert len(cloud["requests"]) == 1


async def test_entitlement_rejection_does_not_start_reauthentication(cloud):
    cloud["status"] = 403
    async with aiohttp.ClientSession() as session:
        client = SensiboClient(session, base_url=cloud["root"])
        with pytest.raises(FeatureUnavailable):
            await client.request("GET", "/v2/pods/example-device/premium_feature")
        assert len(cloud["requests"]) == 1


async def test_false_write_result_is_not_reported_as_success(cloud):
    cloud["body"] = {"status": "success", "result": False}
    async with aiohttp.ClientSession() as session:
        client = SensiboClient(session, base_url=cloud["root"])
        with pytest.raises(SensiboError, match="did not confirm"):
            await client.set_state("example-device", {"on": True})
        assert len(cloud["requests"]) == 1


async def test_malformed_device_list_fails_cleanly(cloud):
    cloud["body"] = {"status": "success", "result": None}
    async with aiohttp.ClientSession() as session:
        client = SensiboClient(session, base_url=cloud["root"])
        with pytest.raises(SensiboError, match="incomplete device list"):
            await client.devices()


async def test_recognition_start_and_status_contract(cloud):
    cloud["body"] = {"status": "success", "result": {"id": 42}}
    async with aiohttp.ClientSession() as session:
        client = SensiboClient(session, base_url=cloud["root"])
        transaction = await client.remote_detection("example-device", "remote_detect_start", None)
        assert transaction == {"recognition_id": "42"}
        assert cloud["requests"][0]["method"] == "POST"
        assert cloud["requests"][0]["url"] == "/v1/pods/example-device/remote"
        assert cloud["requests"][0]["body"] == ""
        assert cloud["requests"][0]["headers"]["Content-Type"] == "application/json"
        cloud["body"] = {"status": "success", "result": {"remoteFound": False, "isRunning": True, "signalCount": 0}}
        assert await client.remote_detection("example-device", "remote_detect_poll", transaction) == {
            "remote_found": False,
            "is_running": True,
            "signal_count": 0,
        }
        assert cloud["requests"][1]["method"] == "GET"
        assert cloud["requests"][1]["url"] == "/v2/pods/example-device/remoteRecognitionSessions/42"
        client.read_only = True
        with pytest.raises(FeatureUnavailable):
            await client.remote_detection("example-device", "remote_detect_start", None)
        assert len(cloud["requests"]) == 2


async def test_recognition_missing_data_is_not_success_or_zero(cloud):
    async with aiohttp.ClientSession() as session:
        client = SensiboClient(session, base_url=cloud["root"])
        cloud["body"] = {"status": "success", "result": {}}
        with pytest.raises(UncertainCommand):
            await client.remote_detection("example-device", "remote_detect_start", None)
        with pytest.raises(SensiboError, match="incomplete recognition"):
            await client.remote_detection("example-device", "remote_detect_poll", {"recognition_id": "42"})
        cloud["body"] = {"status": "success", "result": {"remoteFound": False, "isRunning": False}}
        result = await client.remote_detection("example-device", "remote_detect_poll", {"recognition_id": "42"})
        assert result["signal_count"] is None
        cloud["body"]["result"]["signalCount"] = False
        with pytest.raises(SensiboError, match="invalid signal"):
            await client.remote_detection("example-device", "remote_detect_poll", {"recognition_id": "42"})
