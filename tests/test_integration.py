"""Load the custom component in Home Assistant against a loopback printer."""

import time
from pathlib import Path
from types import MappingProxyType
from unittest.mock import MagicMock

import pytest
from homeassistant import bootstrap, config_entries, loader
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er


@pytest.fixture
async def hass(tmp_path, monkeypatch):
    import aiohttp

    monkeypatch.setattr(
        "homeassistant.helpers.aiohttp_client._async_get_or_create_resolver",
        lambda _: aiohttp.ThreadedResolver(),
    )
    (tmp_path / "custom_components").symlink_to(
        Path(__file__).resolve().parents[1] / "custom_components"
    )
    instance = HomeAssistant(str(tmp_path))
    instance.config.skip_pip = True
    loader.async_setup(instance)
    instance.config_entries = config_entries.ConfigEntries(instance, {})
    # Mount real entity platforms without binding a Home Assistant web server.
    instance.http = MagicMock()
    instance.config.components.add("http")
    await loader.async_get_custom_components(instance)
    assert await bootstrap.async_load_base_functionality(instance)
    try:
        yield instance
    finally:
        await instance.async_stop(force=True)


def legacy_entry(printer):
    return config_entries.ConfigEntry(
        domain="athena2",
        version=1,
        minor_version=1,
        subentries_data=(),
        source="user",
        title="Athena II",
        unique_id=printer.host,
        discovery_keys=MappingProxyType({}),
        data={
            "host": printer.host,
            "port": printer.port,
            "scan_interval": 30,
            "camera_fps": 1,
        },
        options={"scan_interval": 15, "camera_fps": 0.5},
    )


async def test_upgrade_and_recovery(hass, printer):
    entry = legacy_entry(printer)
    batch = printer.routes["/analytic/data/500"]
    delta = time.time_ns() - batch[-1]["ID"]
    for row in batch:
        row["ID"] += delta
    await hass.config_entries.async_add(entry)
    await hass.async_block_till_done()
    assert entry.state is config_entries.ConfigEntryState.LOADED
    assert "athena2" not in hass.services.async_services()
    runtime = entry.runtime_data
    assert runtime.status.update_interval.total_seconds() == 15
    registry = er.async_get(hass)

    def state(key, domain="sensor"):
        entity_id = registry.async_get_entity_id(
            domain, "athena2", f"{entry.entry_id}_{key}"
        )
        assert entity_id, key
        return hass.states.get(entity_id).state

    assert state("status") == "End of Print Job"
    assert state("printing", "binary_sensor") == "off"
    assert state("print_progress") == "unknown"
    assert state("temperature_outside") == "25.4"
    assert state("completed_prints") == "4"
    assert state("camera_online", "binary_sensor") == "on"
    assert state("camera", "camera") == "idle"
    assert len(printer.calls) == 6
    printer.calls.clear()
    await runtime.status.async_refresh()
    await runtime.analytics.async_refresh()
    assert printer.calls == [("GET", "/status"), ("GET", "/analytic/data/500")]
    printer.routes["/analytic/data/500"] = 503
    await runtime.analytics.async_refresh()
    assert state("temperature_outside") == "unavailable"
    assert state("status") == "End of Print Job"
    printer.routes["/analytic/data/500"] = batch
    await runtime.analytics.async_refresh()
    assert state("temperature_outside") == "25.4"
    printer.routes["/status"] = 500
    await runtime.status.async_refresh()
    assert state("status") == "unavailable"
    assert state("camera", "camera") == "idle"
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is config_entries.ConfigEntryState.NOT_LOADED


async def test_config_flow_and_options(hass, printer):
    flow = hass.config_entries.flow
    start = await flow.async_init("athena2", context={"source": "user"})
    assert start["type"] == "form"
    result = await flow.async_configure(
        start["flow_id"], {"host": "bad/path", "port": 80}
    )
    assert result["errors"] and not printer.calls
    printer.routes["/athena-camera/state"] = 404
    printer.routes["/analytic/legend"] = 404
    printer.routes["/printer/stat"] = 404
    printer.routes["/athena-iot/dragonfruit/printer_data"] = 404
    result = await flow.async_configure(
        start["flow_id"], {"host": printer.host, "port": printer.port}
    )
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    entry = result["result"]
    assert entry.state is config_entries.ConfigEntryState.LOADED
    assert entry.runtime_data.status.last_update_success
    assert not entry.runtime_data.analytics.last_update_success
    duplicate = await flow.async_init(
        "athena2",
        context={"source": "user"},
        data={"host": printer.host, "port": printer.port},
    )
    assert duplicate["reason"] == "already_configured"
    options = hass.config_entries.options
    form = await options.async_init(entry.entry_id)
    assert form["type"] == "form"
    result = await options.async_configure(
        form["flow_id"], {"scan_interval": 45, "camera_fps": 2}
    )
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    assert entry.runtime_data.status.update_interval.total_seconds() == 45
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_offline_startup_retries_only_status(hass, printer):
    printer.routes["/status"] = 503
    entry = legacy_entry(printer)
    await hass.config_entries.async_add(entry)
    await hass.async_block_till_done()
    assert entry.state is config_entries.ConfigEntryState.SETUP_RETRY
    assert printer.calls == [("GET", "/status")]
    await hass.config_entries.async_unload(entry.entry_id)


async def test_camera_and_registry_in_ha(hass, printer):
    from io import BytesIO

    from homeassistant.components.camera import (
        async_get_image,
        get_camera_from_entity_id,
    )
    from PIL import Image

    entry = legacy_entry(printer)
    registry = er.async_get(hass)
    existing = registry.async_get_or_create(
        "sensor",
        "athena2",
        f"{entry.entry_id}_status",
        suggested_object_id="my_printer_status",
    )
    await hass.config_entries.async_add(entry)
    await hass.async_block_till_done()
    assert hass.states.get(existing.entity_id).state == "End of Print Job"
    entities = er.async_entries_for_config_entry(registry, entry.entry_id)
    assert len(entities) == 73
    assert len({entity.device_id for entity in entities}) == 1
    assert all(hass.states.get(entity.entity_id) for entity in entities)
    assert ("GET", "/athena-camera/stream") not in printer.calls
    camera_id = registry.async_get_entity_id(
        "camera", "athena2", f"{entry.entry_id}_camera"
    )
    camera = get_camera_from_entity_id(hass, camera_id)
    assert camera.frame_interval == 2
    buf = BytesIO()
    Image.new("RGB", (40, 30), "blue").save(buf, "JPEG")
    printer.routes["/athena-camera/stream"] = b"--boundary\r\n\r\n" + buf.getvalue()
    snapshot = await async_get_image(hass, camera_id)
    assert Image.open(BytesIO(snapshot.content)).size == (30, 40)
    printer.routes["/athena-camera/state"]["result"]["source"]["online"] = False
    await entry.runtime_data.camera.async_refresh()
    assert hass.states.get(camera_id).state == "unavailable"
    assert hass.states.get(existing.entity_id).state == "End of Print Job"
    assert await hass.config_entries.async_unload(entry.entry_id)
