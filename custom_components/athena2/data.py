"""Convert Athena HTTP payloads into typed, display-ready readings."""

from __future__ import annotations

import math
import re
from typing import Any

Readings = dict[str, Any]
HEALTH_FLAGS = ("disk", "heat", "power", "space", "storage", "swap")


class InvalidResponse(ValueError):
    """The printer responded but its payload was unusable."""


def number(value: Any, suffix: str = "") -> float | None:
    """Accept finite numbers and numeric text, keeping zero distinct from missing."""
    if isinstance(value, bool):
        return None
    if isinstance(value, str):
        value = value.strip().removesuffix(suffix)
    try:
        result = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return result if math.isfinite(result) else None


def _count(value: Any) -> int | None:
    n = number(value)
    return int(n) if n is not None and n >= 0 and n.is_integer() else None


def _percent(value: Any) -> float | None:
    n = number(value, "%")
    return n if n is not None and 0 <= n <= 100 else None


def _text(value: Any) -> str | None:
    return value.strip()[:255] if isinstance(value, str) and value.strip() else None


def _flag(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    return None


def _seconds(value: Any) -> float | None:
    ns = number(value)
    return ns / 1e9 if ns is not None and ns >= 0 else None


def status(raw: Any) -> Readings:
    """Normalize the core snapshot without keeping logs or full file paths."""
    if (
        not isinstance(raw, dict)
        or not _text(raw.get("Status"))
        or not ("Printing" in raw and ("LayerID" in raw or "State" in raw))
    ):
        raise InvalidResponse("Unexpected printer status")
    get = raw.get
    printing, paused = _flag(get("Printing")), _flag(get("Paused"))
    layer, total = _count(get("LayerID")), _count(get("LayersCount"))
    path = get("Path")
    filename = (
        _text(path.replace("\\", "/").rsplit("/", 1)[-1])
        if isinstance(path, str)
        else None
    )
    duration = _seconds(get("LayerTime"))
    progress = remaining = None
    if (printing or paused) and total and layer is not None and layer <= total:
        progress = round(100 * layer / total, 2)
        if printing and paused is False and duration:
            remaining = round((total - layer) * duration, 1)
    return {
        "status": _text(get("Status")),
        "printing": printing,
        "paused": paused,
        "halted": _flag(get("Halted")),
        "panicked": _flag(get("Panicked")),
        "force_stop": _flag(get("ForceStop")),
        "auto_shutdown": _flag(get("AutoShutdown")),
        "cast": _flag(get("Cast")),
        "current_layer": layer,
        "print_file": filename,
        "total_layers": total,
        "print_progress": progress,
        "estimated_time_remaining": remaining,
        "layer_time": duration,
        "prev_layer_time": _seconds(get("PrevLayerTime")),
        "plate_height": number(get("PlateHeight")),
        "z_position_raw": number(get("CurrentHeight")),
        "resin_level": number(get("ResinLevelMm")),
        "lamp_hours": number(get("LampHours")),
        "system_temp": number(get("temp"), "°C"),
        "mcu_temp": number(get("mcu")),
        "resin_temp": number(get("resin")),
        "mcu_fan_rpm": number(get("mcu_fan_rpm")),
        "uv_fan_rpm": number(get("uv_fan_rpm")),
        "disk_usage": _percent(get("disk")),
        "memory_usage": _percent(get("mem")),
        "cpu_usage": _percent(get("proc")),
        "process_count": _count(get("proc_numb")),
        "uptime": _text(get("uptime")),
        "hostname": _text(get("Hostname")),
        "ip_address": _text(get("IP")),
        "wifi": _text(get("Wifi")),
        "firmware_version": _text(get("Version")) or _count(get("Version")),
    }


def analytics(legend: list, rows: Any, now: float) -> Readings:
    """Select the latest recent sample for each key, regardless of record order."""
    if not isinstance(rows, list):
        raise InvalidResponse("Unexpected analytics batch")
    newest = {}
    values = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        index, stamp = row.get("T"), row.get("ID")
        if type(index) is not int or not 0 <= index < len(legend):
            continue
        if type(stamp) is not int or not (now - 60) * 1e9 <= stamp <= (now + 10) * 1e9:
            continue
        item = legend[index]
        key = _text(item.get("Key")) if isinstance(item, dict) else None
        value = number(row.get("V"))
        if key and value is not None and stamp > newest.get(key, -1):
            newest[key] = stamp
            values[key] = value
    return values


def _duration(value: Any) -> float | None:
    """Parse compact printer durations, e.g. 19h47m56s."""
    if not isinstance(value, str) or not value:
        return None
    match = re.fullmatch(
        r"(?:(\d+)d)?(?:(\d+)h)?(?:(\d+)m)?(?:(\d+(?:\.\d+)?)s)?", value
    )
    if not match:
        return None
    return number(
        sum(
            float(n or 0) * scale
            for n, scale in zip(match.groups(), (86400, 3600, 60, 1))
        )
    )


def maintenance(raw: Any) -> Readings:
    """Read cumulative counters and independent hardware warnings."""
    if not isinstance(raw, dict) or not isinstance(raw.get("tstat"), dict):
        raise InvalidResponse("Unexpected printer statistics")
    stats = raw["tstat"]
    data = {
        "plate_prints": _count(stats.get("TotalPlatePrints")),
        "completed_prints": _count(stats.get("TotalCompletePrints")),
        "lifetime_layers": _count(stats.get("TotalLayers")),
        "total_print_time": _duration(stats.get("TotalPrintTime")),
        "total_cure_time": _duration(stats.get("TotalCureTime")),
        "total_resin_volume": number(stats.get("TotalResinVolume"), "ml"),
        **{key: _flag(raw.get(key)) for key in HEALTH_FLAGS},
    }
    items = raw.get("consumables")
    if isinstance(items, list):
        for item in items:
            if isinstance(item, dict) and item.get("Name") == "VatFilm":
                data["vat_film_usage"] = _percent(item.get("Usage"))
                data["vat_film_used"] = _count(item.get("Used"))
                data["vat_film_max"] = _count(item.get("Max"))
                break
    return data


def camera_state(raw: Any) -> Readings:
    """Camera connectivity is independent of the status Camera field."""
    if not isinstance(raw, dict) or raw.get("ok") is not True:
        raise InvalidResponse("Invalid camera state")
    result = raw.get("result")
    source = result.get("source") if isinstance(result, dict) else None
    if not isinstance(source, dict) or _flag(source.get("online")) is None:
        raise InvalidResponse("Missing camera source")
    return {
        "camera_online": _flag(source["online"]),
        "camera_fps": number(source.get("captured_fps")),
    }
