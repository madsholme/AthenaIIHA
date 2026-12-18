"""Verify transport boundaries using an actual HTTP listener."""

import aiohttp
import pytest

from custom_components.athena2.api import AthenaClient


async def test_fixed_reads(printer):
    async with aiohttp.ClientSession() as session:
        client = AthenaClient(session, printer.host, printer.port)
        assert (await client.status())["printing"] is False
        for bad in [302, 401, 500, b"not-json", b"x" * 300000, {"Status": "OK"}]:
            printer.routes["/status"] = bad
            with pytest.raises((ValueError, aiohttp.ClientError)):
                await client.status()
        assert printer.calls == [("GET", "/status")] * 7
        for invalid in [
            "bad/host",
            "bad:8080",
            "host?x",
            "evil@host",
            "host#fragment",
            "",
        ]:
            with pytest.raises(ValueError):
                AthenaClient(session, invalid, 80)


def test_read_only_metadata():
    import json
    from pathlib import Path

    package = Path(__file__).resolve().parents[1] / "custom_components" / "athena2"
    assert not (package / "services.yaml").exists()
    strings = json.loads((package / "strings.json").read_text())
    assert "services" not in strings
    assert json.loads((package / "translations" / "en.json").read_text()) == strings
