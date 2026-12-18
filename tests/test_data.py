"""Check the real Athena payloads and synthetic boundary cases."""

import math

import pytest

from custom_components.athena2.data import analytics, camera_state, maintenance, status


def test_idle(samples):
    data = status(samples["status_idle"])
    assert data["status"] == "End of Print Job"
    assert data["printing"] is False
    assert data["paused"] is False
    assert data["print_progress"] is None
    assert data["estimated_time_remaining"] is None
    assert data["prev_layer_time"] == pytest.approx(16.333549494)
    assert data["layer_time"] == pytest.approx(29.244851258)
    assert data["system_temp"] == 55.65
    assert data["disk_usage"] == 51 and data["process_count"] == 22
    assert data["z_position_raw"] == 1504000
    assert "covered" not in data and "current_height" not in data
    assert "log" not in data and "Path" not in data


def test_active_paused_unknown(samples):
    raw = dict(
        samples["status_idle"],
        State=1,
        Printing=True,
        LayerID=1,
        LayersCount=200,
        LayerTime=3_000_000_000,
    )
    assert status(raw)["print_progress"] == 0.5
    assert status(raw)["estimated_time_remaining"] == 597
    assert status(dict(raw, LayersCount=0))["print_progress"] is None
    assert status(dict(raw, LayerID=201))["estimated_time_remaining"] is None
    paused = status(dict(raw, State=3, Printing=False, Paused=True))
    assert paused["print_progress"] == 0.5
    assert paused["estimated_time_remaining"] is None
    raw.pop("Halted")
    invalid = status(
        dict(raw, temp="bad", mcu=True, LayerTime=-1, disk="NaN%", mem="103%")
    )
    for key in [
        "halted",
        "system_temp",
        "mcu_temp",
        "layer_time",
        "disk_usage",
        "memory_usage",
    ]:
        assert invalid[key] is None
    for payload in [None, [], {"Status": "OK"}, {"Status": "OK", "Printing": "false"}]:
        with pytest.raises(ValueError):
            status(payload)


def test_batches(samples):
    rows = samples["analytics_100"]
    labels = samples["legend"]
    now = max(r["ID"] for r in rows) / 1e9
    values = analytics(labels, rows[::-1], now)
    assert len(values) == 17
    assert values["Pressure"] == rows[-1]["V"]
    assert values["TemperatureOutside"] == 25.4
    assert values["TemperatureVatTarget"] == 0
    assert analytics(labels, rows, now + 3600) == {}
    assert analytics(labels, rows, now - 3600) == {}
    mixed = [None, {}, {"T": -1, "ID": 1, "V": 1}, dict(rows[-1], V=math.inf), rows[-1]]
    assert analytics([{"Key": "Test"}] * 7, mixed, now) == {"Test": rows[-1]["V"]}
    assert analytics(labels, [], now) == {}
    with pytest.raises(ValueError):
        analytics(labels, {}, now)


def test_stats_and_camera(samples):
    stats = maintenance(samples["printer_stat"])
    assert stats["completed_prints"] == 4 and stats["plate_prints"] == 5
    assert stats["total_print_time"] == 71276
    assert stats["total_cure_time"] == 10068
    assert stats["total_resin_volume"] == 80.79
    assert stats["vat_film_usage"] == pytest.approx(8.76333)
    assert stats["power"] is False
    empty = maintenance(
        {
            "tstat": {"TotalCureTime": "bad", "TotalPrintTime": "0s"},
            "consumables": [None],
        }
    )
    assert empty["total_cure_time"] is None and empty["total_print_time"] == 0
    assert empty["power"] is None and empty.get("vat_film_usage") is None
    assert camera_state(samples["camera_state"])["camera_online"] is True
    assert (
        camera_state({"ok": True, "result": {"source": {"online": False}}})[
            "camera_online"
        ]
        is False
    )
    with pytest.raises(ValueError):
        camera_state({"ok": False})


def test_status_preserves_job_context_without_directory(samples):
    raw = dict(
        samples["status_idle"],
        Path="/private/location/model.nanodlp",
        Printing=True,
        State=1,
    )
    assert status(raw)["print_file"] == "model.nanodlp"
    assert status(dict(raw, Path=None))["print_file"] is None
