"""Rate-limited, rotated snapshots for Home Assistant's MJPEG viewer."""

from __future__ import annotations

import asyncio
import logging
from io import BytesIO
from time import monotonic

import aiohttp
from homeassistant.components.camera import Camera
from PIL import Image

from . import AthenaEntry
from .const import CONF_CAMERA_FPS, DEFAULT_CAMERA_FPS
from .entity import AthenaEntity

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass, entry: AthenaEntry, async_add_entities):
    async_add_entities([Athena2Camera(entry)])


def _rotate(frame: bytes) -> bytes:
    """Perform all decoding, clockwise rotation and encoding in a worker."""
    with Image.open(BytesIO(frame), formats=["JPEG"]) as image:
        if image.width * image.height > 12_000_000:
            raise ValueError("Camera image exceeds pixel limit")
        rotated = image.transpose(Image.Transpose.ROTATE_270)
        output = BytesIO()
        rotated.save(output, "JPEG", quality=85)
        return output.getvalue()


class Athena2Camera(AthenaEntity, Camera):
    _attr_name = "Camera"

    def __init__(self, entry: AthenaEntry):
        Camera.__init__(self)
        runtime = entry.runtime_data
        super().__init__(entry, runtime.camera, "camera")
        self._client = runtime.client
        fps = entry.options.get(
            CONF_CAMERA_FPS, entry.data.get(CONF_CAMERA_FPS, DEFAULT_CAMERA_FPS)
        )
        self._attr_frame_interval = 1.0 / fps
        self._lock = asyncio.Lock()
        self._frame: bytes | None = None
        self._expires = 0.0

    @property
    def available(self) -> bool:
        return (
            super().available
            and (self.coordinator.data or {}).get("camera_online") is True
        )

    async def async_camera_image(
        self, width: int | None = None, height: int | None = None
    ) -> bytes | None:
        async with self._lock:
            if not self.available:
                self._frame = None
                return None
            if monotonic() < self._expires:
                return self._frame
            try:
                frame = await self._client.frame()
                self._frame = await self.hass.async_add_executor_job(_rotate, frame)
            except (
                TimeoutError,
                aiohttp.ClientError,
                OSError,
                ValueError,
                Image.DecompressionBombError,
            ) as err:
                _LOGGER.debug("Could not read Athena camera frame: %s", err)
                self._frame = None
            self._expires = monotonic() + self.frame_interval
            return self._frame
