# Concepts3D Athena II for Home Assistant

Version 2.0.0 provides **read-only monitoring and an on-demand camera** over the local network. It creates one device with 58 sensors, 14 binary sensors and one camera. It sends no printer commands.

The integration targets Home Assistant 2025.10 and later. Tests use Home Assistant 2026.12.1 and responses from an Athena II 16K 8-bit running firmware 11420. Other models and firmware versions may expose different data. Use a trusted network because the printer connection uses plain HTTP.

## Upgrading from v1

Keep the existing Home Assistant integration entry. The domain, entry schema, device identifier, scan interval and camera rate settings are unchanged. Existing entity IDs are retained for 44 sensors, seven binary sensors and the camera. Review dashboards and automations before upgrading.

- V2 removes the seven v1 actions for start, pause, resume, cancel, automatic shutdown, shutdown and reboot. Disable or update any callers. The auto shutdown binary sensor still reports the setting.
- The old Covered entity is retired. The firmware field may describe masked print regions. **Do not use it as a physical lid sensor or safety interlock.**
- Raw Z position replaces Current Height because the conversion to millimetres is unverified. Plate Height still reports millimetres.
- VOC Inlet Index and VOC Outlet Index replace the two percentage sensors. The printer gives no percentage scale or quality direction.
- Existing Inside and Outside temperature IDs now have resin and UV labels, including their targets, following the printer's metric legend. The vat reading is separate.
- Layer times and the rough remaining-time estimate now use seconds after converting nanoseconds. V1 history is unchanged and can contain incorrectly scaled readings.
- Progress is unknown when idle. Its file attribute contains only the filename. A paused job can retain progress, but has no running countdown.

Home Assistant may retain unavailable registry entries for the four retired entities. The integration leaves those entries and their history intact.

## Installation

### Manual installation or local v2 ZIP

1. Back up your existing integration folder if upgrading. Replace the whole `custom_components/athena2` folder under the Home Assistant configuration directory. The manual ZIP contains the `custom_components` directory and can be extracted there. Remove any obsolete v1 `services.yaml` left by an overlay extraction.
2. Restart Home Assistant. For an existing printer, verify its entities under **Settings → Devices & services**.
3. For a new printer, choose **Add integration → Concepts3D Athena II**. Enter a bare IP address or hostname and the HTTP port (default 80). Do not include a scheme or path.

### HACS

Once v2 is published, add [this repository](https://github.com/madsholme/AthenaIIHA) as a custom repository of type Integration, download version 2.0.0 or later and restart Home Assistant. Follow the setup steps above. An unpublished worktree is available only through local installation.

## Monitoring

| Group | Readings |
| --- | --- |
| Job | Status, printing, paused, halted, panicked, force stop, cast, auto shutdown, layer counters, progress, layer times, remaining estimate, raw Z position and plate height |
| Print process | Resin level, lamp hours, pressure, lift and layer height, dynamic wait, cure time, speed, solid area, area count and largest area |
| Temperatures and air | System, MCU, resin, resin analytics, UV, vat, chamber, PTC, available targets, MCU/UV/PTC/AEGIS fans and inlet/outlet VOC indices |
| Maintenance | Completed and total plate prints, lifetime layers, print and cure time, resin volume and vat film usage, used count and limit |
| Health | Disk corruption, low disk space, storage problems, power problems, thermal throttling and swap warnings |
| System | Disk, RAM, CPU, process count, uptime, hostname, IP address, firmware and Wi-Fi |
| Camera | Online status, source capture rate and clockwise-rotated JPEG frames |

The printer can retain the previous job's layer values after a print. Use the printing and paused flags alongside progress. Remaining time is the remaining layer count multiplied by the reported layer time. It can change as a print progresses. The difference between plate prints and completed prints is not a verified failure count.

### Polling and camera settings

Open **Settings → Devices & services → Concepts3D Athena II → Configure** to change the intervals.

- **Scan interval** defaults to 30 seconds (10–300). Status and one batch of up to 500 analytics records refresh independently. Printer metadata and the metric legend are read at setup. A missing legend is retried at the next analytics refresh.
- **Maintenance** refreshes every five minutes. Camera health refreshes every 60 seconds or at the configured scan interval when that is longer. Optional endpoint failures leave the other groups running.
- **Camera frame rate** defaults to 1 fps (0.1–5). Each requested frame comes from a short-lived MJPEG connection. Concurrent viewers share a rate-limited frame. JPEG rotation runs off the Home Assistant event loop. The source camera and network may limit actual speed. No image is requested by routine monitoring.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Setup fails | Confirm the hostname and port are reachable from Home Assistant and that `/status` returns the printer's JSON directly. The integration rejects redirects and does not implement login. |
| Some values are unknown | Idle printers omit many print-only metrics. Analytics uses the newest matching record up to 60 seconds old at poll time and allows 10 seconds of future clock skew. Check printer and HA clocks. |
| A group is unavailable | Check that the corresponding endpoint is supported. The group retries independently. Reconnect or reload after a firmware or legend change. |
| Camera is unavailable | Check the printer's camera and `/athena-camera/state`. The source must report online. Invalid, oversized or timed-out frames are discarded. |

## Development

See the [API inventory](docs/athena-ii-v2-api.md) for the observed payloads and remaining hardware checks. The test suite uses sanitized fixtures and a loopback HTTP simulator. It loads the real Home Assistant entity platforms in a temporary configuration directory. It does not require printer access.

With Python 3.14 and uv, run from the repository root.

```sh
uv venv --python 3.14
uv pip install -r requirements-test.txt
.venv/bin/python -m pytest -q
.venv/bin/ruff check custom_components tests
.venv/bin/ruff format --check custom_components tests
```

The optional system library libturbojpeg accelerates Home Assistant camera snapshots. The integration uses Pillow for rotation. Hardware verification so far covers idle telemetry and one decoded camera frame. Active and paused behavior has been tested with simulated data only.

## License and support

MIT license. Report issues on the [issue tracker](https://github.com/madsholme/AthenaIIHA/issues). Redact network details, filenames and logs before attaching any examples.
