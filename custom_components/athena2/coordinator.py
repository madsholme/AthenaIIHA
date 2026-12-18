"""Independent polling lifecycles for one printer."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import timedelta

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import AthenaClient
from .const import (
    CONF_SCAN_INTERVAL,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MANUFACTURER,
    MODEL,
)
from .data import Readings

_LOGGER = logging.getLogger(__name__)
Polling = DataUpdateCoordinator[Readings]


@dataclass
class AthenaRuntime:
    """Shared resources owned by one config entry."""

    client: AthenaClient
    device: DeviceInfo
    status: Polling
    analytics: Polling
    maintenance: Polling
    camera: Polling


async def async_create_runtime(
    hass: HomeAssistant, entry: ConfigEntry
) -> AthenaRuntime:
    host = entry.data[CONF_HOST]
    interval = entry.options.get(
        CONF_SCAN_INTERVAL, entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
    )
    client = AthenaClient(
        async_get_clientsession(hass), host, entry.data.get(CONF_PORT, DEFAULT_PORT)
    )

    def poll(read: Callable[[], Awaitable[Readings]], seconds: int) -> Polling:
        async def update() -> Readings:
            try:
                return await read()
            except ValueError as err:
                raise UpdateFailed(str(err)) from err

        return DataUpdateCoordinator(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"Athena II {host} {read.__name__}",
            update_interval=timedelta(seconds=seconds),
            update_method=update,
            always_update=False,
        )

    status = poll(client.status, interval)
    await status.async_config_entry_first_refresh()
    analytics = poll(client.analytics, interval)
    maintenance = poll(client.maintenance, max(300, interval))
    camera = poll(client.camera_state, max(60, interval))

    async def identity() -> dict:
        try:
            return await client.identity()
        except (aiohttp.ClientError, TimeoutError, ValueError):
            _LOGGER.debug("Printer metadata unavailable for %s", host)
            return {}

    # Secondary endpoints can fail independently and recover on their own schedules.
    info, *_ = await asyncio.gather(
        identity(),
        analytics.async_refresh(),
        maintenance.async_refresh(),
        camera.async_refresh(),
    )
    firmware = status.data["firmware_version"]
    device = DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=info.get("printerName", entry.title),
        manufacturer=MANUFACTURER,
        model=info.get("machineType", MODEL),
        sw_version=str(firmware) if firmware is not None else None,
    )
    return AthenaRuntime(client, device, status, analytics, maintenance, camera)
