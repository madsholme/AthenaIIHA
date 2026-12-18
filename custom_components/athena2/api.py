"""Read-only, bounded HTTP access to a single configured Athena printer."""

from __future__ import annotations

import asyncio
import json
import re
import time
from ipaddress import ip_address

import aiohttp
from yarl import URL

from . import data

MAX_JSON = 256 * 1024
MAX_FRAME = 4 * 1024 * 1024


def validate_host(host: str) -> str:
    """Only allow a hostname or bare IP, never a URL, path or credentials."""
    if not isinstance(host, str) or not host or len(host) > 253 or "%" in host:
        raise ValueError("Invalid host")
    try:
        return str(ip_address(host))
    except ValueError:
        if not all(
            re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?", label)
            for label in host.rstrip(".").split(".")
        ):
            raise ValueError("Invalid host") from None
        return host.lower()


class AthenaClient:
    """Expose just the read operations needed for monitoring."""

    def __init__(self, session: aiohttp.ClientSession, host: str, port: int):
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("Invalid port")
        self._base = URL.build(scheme="http", host=validate_host(host), port=port)
        self._session = session
        self._legend: list | None = None

    def _get(self, path: str):
        return self._session.get(self._base.with_path(path), allow_redirects=False)

    async def _json(self, path: str):
        async with asyncio.timeout(6), self._get(path) as response:
            if response.status != 200:
                raise ValueError(f"{path} returned HTTP {response.status}")
            buf = bytearray()
            async for chunk in response.content.iter_chunked(16384):
                buf.extend(chunk)
                if len(buf) > MAX_JSON:
                    raise ValueError("Oversized JSON response")
            return json.loads(buf.decode("utf-8-sig"))

    async def status(self):
        return data.status(await self._json("/status"))

    async def analytics(self):
        if self._legend is None:
            legend = await self._json("/analytic/legend")
            if not isinstance(legend, list) or not any(
                isinstance(i, dict) and i.get("Key") for i in legend
            ):
                raise ValueError("Invalid analytics legend")
            self._legend = legend
        rows = await self._json("/analytic/data/500")
        return data.analytics(self._legend, rows, time.time())

    async def maintenance(self):
        return data.maintenance(await self._json("/printer/stat"))

    async def camera_state(self):
        return data.camera_state(await self._json("/athena-camera/state"))

    async def identity(self):
        raw = await self._json("/athena-iot/dragonfruit/printer_data")
        if not isinstance(raw, dict):
            raise data.InvalidResponse("Invalid printer identity")
        return {
            key: raw[key].strip()[:100]
            for key in ("printerName", "machineType")
            if isinstance(raw.get(key), str) and raw[key].strip()
        }

    async def frame(self) -> bytes:
        """Read one bounded JPEG and close the streaming response immediately."""
        async with asyncio.timeout(8), self._get("/athena-camera/stream") as response:
            if response.status != 200:
                raise ValueError(f"Camera returned HTTP {response.status}")
            buf = bytearray()
            start = -1
            async for chunk in response.content.iter_chunked(16384):
                offset = max(0, len(buf) - 1)
                buf.extend(chunk)
                if start < 0:
                    start = buf.find(b"\xff\xd8", offset)
                if start >= 0:
                    end = buf.find(b"\xff\xd9", max(start + 2, offset))
                    if end >= 0 and end + 2 <= MAX_FRAME:
                        return bytes(buf[start : end + 2])
                if len(buf) >= MAX_FRAME:
                    break
            raise ValueError("No complete JPEG within frame limit")
