"""Keep device and unique IDs consistent across all platforms."""

from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import AthenaEntry
from .coordinator import Polling


class AthenaEntity(CoordinatorEntity[Polling]):
    _attr_has_entity_name = True

    def __init__(self, entry: AthenaEntry, coordinator: Polling, key: str):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = entry.runtime_data.device
