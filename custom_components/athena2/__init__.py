"""Read-only monitoring for the Concepts3D Athena II."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import AthenaRuntime, async_create_runtime

PLATFORMS = (Platform.SENSOR, Platform.BINARY_SENSOR, Platform.CAMERA)
AthenaEntry = ConfigEntry[AthenaRuntime]


async def async_setup_entry(hass: HomeAssistant, entry: AthenaEntry) -> bool:
    """Start monitoring without registering any printer controls."""
    entry.runtime_data = await async_create_runtime(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: AthenaEntry) -> bool:
    """Home Assistant removes coordinator listeners and cancels polling."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
