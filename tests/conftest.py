"""Loopback-only Athena API simulator."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer


@pytest.fixture
def samples():
    folder = Path(__file__).parent / "fixtures" / "athena2_11420"
    return {f.stem: json.loads(f.read_text()) for f in folder.glob("*.json")}


@pytest.fixture
async def printer(samples):
    routes = {
        "/status": samples["status_idle"],
        "/analytic/legend": samples["legend"],
        "/analytic/data/500": samples["analytics_100"],
        "/printer/stat": samples["printer_stat"],
        "/athena-camera/state": samples["camera_state"],
        "/athena-iot/dragonfruit/printer_data": samples["printer_data"],
    }
    calls = []

    async def handle(request):
        calls.append((request.method, request.path_qs))
        result = routes.get(request.path_qs, 404)
        if isinstance(result, int):
            return web.Response(status=result, headers={"Location": "/forbidden"})
        if isinstance(result, bytes):
            return web.Response(body=result)
        return web.json_response(result)

    app = web.Application()
    app.router.add_route("*", "/{path:.*}", handle)
    async with TestServer(app) as server:
        yield SimpleNamespace(
            host=server.host, port=server.port, routes=routes, calls=calls
        )
