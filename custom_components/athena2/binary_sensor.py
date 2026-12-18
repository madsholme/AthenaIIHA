"""Printer flags, health warnings and camera connectivity."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass as Class
from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory

from . import AthenaEntry
from .entity import AthenaEntity

STATUS = (
    BinarySensorEntityDescription(
        key="printing", name="Printing", device_class=Class.RUNNING
    ),
    BinarySensorEntityDescription(key="paused", name="Paused", icon="mdi:pause"),
    BinarySensorEntityDescription(
        key="halted", name="Halted", device_class=Class.PROBLEM
    ),
    BinarySensorEntityDescription(
        key="panicked", name="Panicked", device_class=Class.PROBLEM
    ),
    BinarySensorEntityDescription(
        key="force_stop", name="Force Stop", icon="mdi:hand-back-right"
    ),
    BinarySensorEntityDescription(
        key="auto_shutdown", name="Auto Shutdown", icon="mdi:power"
    ),
    BinarySensorEntityDescription(key="cast", name="Cast", icon="mdi:cast"),
)
WARNINGS = tuple(
    BinarySensorEntityDescription(
        key=key,
        name=name,
        device_class=Class.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
    )
    for key, name in (
        ("disk", "Disk corruption"),
        ("heat", "Thermal throttling"),
        ("power", "Power problem"),
        ("space", "Low disk space"),
        ("storage", "Storage problem"),
        ("swap", "Swap usage warning"),
    )
)
CAMERA = BinarySensorEntityDescription(
    key="camera_online",
    name="Camera online",
    device_class=Class.CONNECTIVITY,
    entity_category=EntityCategory.DIAGNOSTIC,
)


async def async_setup_entry(hass, entry: AthenaEntry, async_add_entities):
    runtime = entry.runtime_data
    async_add_entities(
        AthenaBinarySensor(entry, coord, desc)
        for coord, descs in (
            (runtime.status, STATUS),
            (runtime.maintenance, WARNINGS),
            (runtime.camera, (CAMERA,)),
        )
        for desc in descs
    )


class AthenaBinarySensor(AthenaEntity, BinarySensorEntity):
    def __init__(self, entry, coord, description):
        super().__init__(entry, coord, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        return (self.coordinator.data or {}).get(self.entity_description.key)
