"""Verify frame handling without contacting any camera."""

import asyncio
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock

import aiohttp
import pytest
from PIL import Image

from custom_components.athena2.api import AthenaClient
from custom_components.athena2.camera import Athena2Camera


def jpeg():
    image = Image.new("RGB", (48, 32), "red")
    image.paste("blue", (0, 16, 48, 32))
    buf = BytesIO()
    image.save(buf, "JPEG")
    return buf.getvalue()


async def test_rotation_rate_limit_and_error(printer):
    path = "/athena-camera/stream"
    printer.routes[path] = (
        b"--x\r\nContent-Type: image/jpeg\r\n\r\n" + jpeg() + b"\r\n--x\r\n" + jpeg()
    )
    async with aiohttp.ClientSession() as session:
        client = AthenaClient(session, printer.host, printer.port)
        state = SimpleNamespace(data={"camera_online": True}, last_update_success=True)
        runtime = SimpleNamespace(client=client, device={}, camera=state)
        entry = SimpleNamespace(
            runtime_data=runtime, entry_id="test", options={"camera_fps": 5}, data={}
        )
        camera = Athena2Camera(entry)
        camera.hass = SimpleNamespace(
            async_add_executor_job=AsyncMock(side_effect=asyncio.to_thread)
        )
        assert not printer.calls and camera.frame_interval == 0.2
        a, b = await asyncio.gather(
            camera.async_camera_image(), camera.async_camera_image()
        )
        assert a == b and printer.calls == [("GET", path)]
        with Image.open(BytesIO(a)) as image:
            assert image.size == (32, 48)
            assert image.getpixel((4, 4))[2] > 200
        assert camera.hass.async_add_executor_job.await_count == 1
        state.data["camera_online"] = False
        assert not camera.available and await camera.async_camera_image() is None
        state.data["camera_online"] = True
        printer.routes[path] = b"\xff\xd8invalid\xff\xd9"
        await asyncio.sleep(0.21)
        assert await camera.async_camera_image() is None
        assert len(printer.calls) == 2


async def test_bad_streams(printer):
    async with aiohttp.ClientSession() as session:
        client = AthenaClient(session, printer.host, printer.port)
        for response in [
            302,
            b"missing JPEG",
            b"\xff\xd8" + b"x" * (4 * 1024 * 1024) + b"\xff\xd9",
        ]:
            printer.routes["/athena-camera/stream"] = response
            with pytest.raises(ValueError):
                await client.frame()
        assert printer.calls == [("GET", "/athena-camera/stream")] * 3
