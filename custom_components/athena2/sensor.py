"""Sensor mappings for status, legend-keyed analytics, maintenance and camera."""

from dataclasses import dataclass

from homeassistant.components.sensor import SensorDeviceClass as Class
from homeassistant.components.sensor import (
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.components.sensor import SensorStateClass as State
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfLength,
    UnitOfTemperature,
    UnitOfTime,
    UnitOfVolume,
)

from . import AthenaEntry
from .entity import AthenaEntity


@dataclass(frozen=True, kw_only=True)
class Reading(SensorEntityDescription):
    """The analytics legend key is independent of the entity unique ID."""

    metric: str | None = None


def measurement(
    key, name, unit=None, device_class=None, *, metric=None, icon=None, precision=None
):
    return Reading(
        key=key,
        name=name,
        native_unit_of_measurement=unit,
        device_class=device_class,
        metric=metric,
        icon=icon,
        state_class=State.MEASUREMENT,
        suggested_display_precision=precision,
    )


def temperature(key, name, metric=None):
    return measurement(
        key,
        name,
        UnitOfTemperature.CELSIUS,
        Class.TEMPERATURE,
        metric=metric,
        precision=1,
    )


def total(key, name, unit=None, device_class=None):
    return Reading(
        key=key,
        name=name,
        native_unit_of_measurement=unit,
        device_class=device_class,
        state_class=State.TOTAL_INCREASING,
    )


DIAGNOSTIC = EntityCategory.DIAGNOSTIC
SECONDS = UnitOfTime.SECONDS
MM = UnitOfLength.MILLIMETERS

STATUS = (
    Reading(key="status", name="Status", icon="mdi:printer-3d"),
    measurement("current_layer", "Current Layer", icon="mdi:layers"),
    Reading(key="total_layers", name="Total Layers", icon="mdi:layers-triple"),
    measurement(
        "print_progress",
        "Print Progress",
        PERCENTAGE,
        icon="mdi:progress-clock",
        precision=1,
    ),
    measurement(
        "estimated_time_remaining",
        "Estimated Time Remaining",
        SECONDS,
        Class.DURATION,
        precision=0,
    ),
    measurement("layer_time", "Layer Time", SECONDS, Class.DURATION, precision=3),
    measurement(
        "prev_layer_time", "Previous Layer Time", SECONDS, Class.DURATION, precision=3
    ),
    measurement("plate_height", "Plate Height", MM, Class.DISTANCE),
    Reading(key="z_position_raw", name="Raw Z position", entity_category=DIAGNOSTIC),
    temperature("system_temp", "System Temperature"),
    temperature("mcu_temp", "MCU Temperature"),
    temperature("resin_temp", "Resin Temperature"),
    measurement("mcu_fan_rpm", "MCU Fan Speed", "RPM", icon="mdi:fan"),
    measurement("uv_fan_rpm", "UV Fan Speed", "RPM", icon="mdi:fan"),
    measurement("resin_level", "Resin Level", MM, Class.DISTANCE),
    total("lamp_hours", "Lamp Hours", UnitOfTime.HOURS, Class.DURATION),
    measurement("disk_usage", "Disk Usage", PERCENTAGE, icon="mdi:harddisk"),
    measurement("memory_usage", "Memory Usage", PERCENTAGE, icon="mdi:memory"),
    measurement("cpu_usage", "CPU Usage", PERCENTAGE, icon="mdi:chip"),
    measurement("process_count", "Process Count", icon="mdi:counter"),
    *(
        Reading(key=key, name=name, entity_category=DIAGNOSTIC)
        for key, name in (
            ("uptime", "Uptime"),
            ("hostname", "Hostname"),
            ("ip_address", "IP Address"),
            ("firmware_version", "Firmware Version"),
            ("wifi", "WiFi"),
        )
    ),
)

ANALYTICS = (
    measurement("pressure", "Pressure", metric="Pressure", precision=2),
    temperature("temperature_vat", "Vat Temperature", "TemperatureVat"),
    temperature(
        "temperature_vat_target", "Vat Temperature Target", "TemperatureVatTarget"
    ),
    temperature("temperature_chamber", "Chamber Temperature", "TemperatureChamber"),
    temperature(
        "temperature_chamber_target",
        "Chamber Temperature Target",
        "TemperatureChamberTarget",
    ),
    temperature(
        "temperature_inside", "Resin Temperature (Analytics)", "TemperatureInside"
    ),
    temperature(
        "temperature_inside_target",
        "Resin Temperature Target",
        "TemperatureInsideTarget",
    ),
    temperature("temperature_outside", "UV Temperature", "TemperatureOutside"),
    temperature(
        "temperature_outside_target",
        "UV Temperature Target",
        "TemperatureOutsideTarget",
    ),
    temperature("temperature_ptc", "PTC Temperature", "TemperaturePTC"),
    temperature(
        "temperature_ptc_target", "PTC Temperature Target", "TemperaturePTCTarget"
    ),
    measurement(
        "ptc_fan_rpm", "PTC Fan Speed", "RPM", metric="PTCFanRPM", icon="mdi:fan"
    ),
    measurement(
        "aegis_fan_rpm", "AEGIS Fan Speed", "RPM", metric="AEGISFanRPM", icon="mdi:fan"
    ),
    measurement("voc_inlet_index", "VOC Inlet Index", metric="VOCInlet", precision=0),
    measurement(
        "voc_outlet_index", "VOC Outlet Index", metric="VOCOutlet", precision=0
    ),
    measurement("lift_height", "Lift Height", MM, Class.DISTANCE, metric="LiftHeight"),
    measurement(
        "layer_height", "Layer Height", MM, Class.DISTANCE, metric="LayerHeight"
    ),
    measurement(
        "dynamic_wait", "Dynamic Wait", SECONDS, Class.DURATION, metric="DynamicWait"
    ),
    measurement("cure", "Cure Time", SECONDS, Class.DURATION, metric="Cure"),
    measurement("speed", "Speed", "mm/s", metric="Speed"),
    measurement("solid_area", "Solid Area", "px", metric="SolidArea"),
    measurement("area_count", "Area Count", metric="AreaCount"),
    measurement("largest_area", "Largest Area", "px", metric="LargestArea"),
)

MAINTENANCE = (
    total("completed_prints", "Completed prints"),
    total("plate_prints", "Plate prints"),
    total("lifetime_layers", "Lifetime layers"),
    total("total_print_time", "Total print time", SECONDS, Class.DURATION),
    total("total_cure_time", "Total cure time", SECONDS, Class.DURATION),
    total(
        "total_resin_volume", "Total resin used", UnitOfVolume.MILLILITERS, Class.VOLUME
    ),
    measurement("vat_film_usage", "Vat film usage", PERCENTAGE, precision=2),
    Reading(key="vat_film_used", name="Vat film used", entity_category=DIAGNOSTIC),
    Reading(key="vat_film_max", name="Vat film limit", entity_category=DIAGNOSTIC),
)
CAMERA = Reading(
    key="camera_fps",
    name="Camera capture rate",
    native_unit_of_measurement="fps",
    entity_category=DIAGNOSTIC,
)


async def async_setup_entry(hass, entry: AthenaEntry, async_add_entities):
    runtime = entry.runtime_data
    async_add_entities(
        AthenaSensor(entry, coord, desc)
        for coord, descs in (
            (runtime.status, STATUS),
            (runtime.analytics, ANALYTICS),
            (runtime.maintenance, MAINTENANCE),
            (runtime.camera, (CAMERA,)),
        )
        for desc in descs
    )


class AthenaSensor(AthenaEntity, SensorEntity):
    entity_description: Reading

    def __init__(self, entry, coord, description):
        super().__init__(entry, coord, description.key)
        self.entity_description = description

    @property
    def native_value(self):
        desc = self.entity_description
        return (self.coordinator.data or {}).get(desc.metric or desc.key)

    @property
    def extra_state_attributes(self):
        """Keep the original progress attributes, omitting directory information."""
        if self.entity_description.key != "print_progress":
            return None
        return {
            key: self.coordinator.data.get(key)
            for key in ("current_layer", "total_layers", "print_file")
        }
