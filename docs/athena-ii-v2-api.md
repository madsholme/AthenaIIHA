# Athena II v2 API inventory

## Observed on an idle Athena II, 18 December 2026

The printer identified itself as `Athena2-16K`, 8-bit, build `athena`, version `11420`. Ten bounded GET requests returned HTTP 200 and `application/json` without credentials on this installation. The initial inventory excluded redirects, controls, configuration dumps, plate lists and camera streams. A subsequent read-only v2 smoke test on the idle printer retrieved a single frame in memory. This is a post-print observation of one firmware version. Active printing, errors and other models remain unverified.

[Sanitized fixtures](../tests/fixtures/athena2_11420/) retain the response types and field names. Network details, printer and job names, plate ID and log contents were replaced. Timestamps were shifted together. The smaller analytics window is retained. The larger window and scalar reads are summarized here.

| Observed route | What the response establishes |
| --- | --- |
| `/status` | 47 fields. `State=0`, `Printing=false`, `Paused=false`, `Status="End of Print Job"`. Job fields persist. `LayerID=1`, `LayersCount=437`, `LayerSinceStart=437`. Dividing the two layer counters while idle would yield a misleading progress value. No explicit progress or ETA value was present. |
| `/athena-iot/dragonfruit/printer_data` | Machine type, friendly name, 16K screen, bit depth, resolution 15120 × 6230 and pixel size X=14, Y=19. No serial or pixel-size unit in the response. |
| `/analytic/legend` | Array of 28 entries with `Key`, `Name`, `Type` and `Decimal`. Resolve series positions against this array. Do not assign units from the key alone. |
| `/analytic/data/100` and `/analytic/data/500` | Arrays of 100 and 500 timestamped records spanning 3.99 and 20.37 seconds. Both contained the same 17 series. Pressure accounted for 84 and 425 records respectively. The other series appeared only once each in the smaller sample. |
| `/analytic/value/9` and `/analytic/value/7` | JSON numbers 16.333 and 26.4 respectively. The layer time remained available long after printing stopped even though series 9 was absent from both batches. Treat it as historical while idle. |
| `/athena-camera/state` | `ok=true` with `result.source.online=true`, 1920 × 1080 at 2 fps, zero stream clients. The status field `Camera` was 0. Use the nested camera state for availability. A separate stream check successfully rotated a JPEG to 1080 × 1920. Physical orientation was not visually verified. |
| `/printer/stat` | `tstat` contains strings for plate prints, completed prints, total layers, cure and print durations, resin volume and cost. The consumables list includes vat film usage, maximum and used count. Six warning booleans were false. See [upstream labels][health]. |
| `/stat` | Six numeric phase timings including exposure, G-code and waits. The UI scales these by 10⁹. Their reset boundary is unknown. |

### Implications for v2

- **Timing.** `PrevLayerTime=16333549494` corresponds to 16.333549494 seconds and closely matches `layer_time=16.333` and metric 9. `LayerTime=29244851258` corresponds to 29.244851258 seconds. Keep those separate. Confirm the ETA calculation while printing. `CurrentHeight=1504000` does not establish a conversion to mm.
- **Sensor names.** IDs 7 and 8 have keys `TemperatureInside` and `TemperatureOutside` but the printer calls them resin and UV temperatures. IDs 12 and 13 are their respective targets. Vat temperature is separate at 18. IDs 26 and 27 are VOC indices with no percentage or quality direction established. Pressure has no physical unit in the legend. Speed is mm/s and area is in pixels.
- **Polling.** The observed idle series were 6, 7, 8, 11, 12, 15, 16 and 18–27. A bounded batch can serve these with one request. Preserve timestamps, reject stale samples and retain zeros. Never interpret a missing series as zero. V2 uses 500 records. Check coverage during a print before tuning that window.
- **Maintenance.** `TotalCompletePrints` and `TotalPlatePrints` are distinct counters. Their difference does not establish failures. Counters may reset. Parse duration strings and volume units explicitly. No currency was provided. Vat film `Usage` matched `100 × Used / Max`. The warning fields are `disk` (corruption), `heat`, `power`, `space`, `storage` and `swap`. They are independent of disk utilization in `/status`.

## Evidence and scope

- DragonFruit [Athena network handlers][handlers] and [native client][rust] at `2fb3b24` (14 December 2026) are the strongest Athena-specific evidence. Its [printer presets][presets] include Athena II 12K and 16K. Its internal operation names such as `printer/status` are different from the printer's HTTP paths.
- NanoDLP [web UI][ui] at `d8f8f77` and [OpenAPI specification][spec] at `4b28000` show upstream behavior. Vendor firmware can differ. The specification omits `/status` even though both clients use it.
- Athena2HA [v1 constants](../custom_components/athena2/const.py), [coordinator](../custom_components/athena2/coordinator.py) and [sensor definitions](../custom_components/athena2/sensor.py) at `15ef18b` show legacy expectations. The [Orion client][orion] on its default branch targets Odyssey on port 12357 by default. Its POST commands are outside this inventory.

## Source inventory

All paths below use GET. This is a source inventory, not a list to probe automatically.

| Path | Evidence | Possible use and limits |
| --- | --- | --- |
| `/status` | [DragonFruit][status], [NanoDLP UI][ui], v1 | One core poll for job and system state. DragonFruit tolerates a UTF-8 BOM and checks several known fields. Validate the JSON object even if the content type is wrong. |
| `/athena-iot/dragonfruit/printer_data` | [DragonFruit][identity] | Optional setup metadata. Reads `printerName`, `machineType`, `screentype`, `bitdepth`, `pixelsize` and `resolution`. A friendly name is mutable. No stable serial is established here. |
| `/json/db/machine.json` | [DragonFruit][machine] | Reads `Name` for model matching. Avoid fetching full machine configuration by default. |
| `/athena-camera/state`, `/athena-camera/stream` | [DragonFruit][camera], v1 stream | State may be JSON or text with an optional snapshot URL. Open the stream only on demand. A reachable URL, redirect or authentication challenge does not prove a usable image. |
| `/plates/list/json` | [DragonFruit][plates], [OpenAPI][spec] | Stored jobs. Match by `PlateID`. Possible metadata includes `Path`, `LayersCount`, `LayerHeight`, `PrintTime` and `UsedMaterial`. This is not a completion history. |
| `/json/db/profiles.json` | [DragonFruit][handlers] | Material profiles. Avoid routine polling and collecting full profiles. |
| `/analytic/legend`, `/analytic/data/{count}` | [OpenAPI][analytics], [dashboard][dashboard], [chart parser][chart] | Candidate metric descriptions and batched readings. Verify mapping, freshness and available history before replacing v1 reads. |
| `/analytic/value/{kpi}` | [OpenAPI][analytics], v1 | Individual metric. Only consider verified IDs and units where batching is insufficient. |
| `/stat`, `/printer/stat`, `/plates/history` | [OpenAPI][spec], [UI timing breakdown][timing] | The UI treats `/stat` as timing data. The observed printer counters are listed above. History is documented as HTML. |

## Interpreting status safely

- [DragonFruit monitoring][monitor] interprets numeric `State` values 0–4 as idle, printing, pausing, paused and cancelling respectively. It also handles 5 with `Printing` true. These are client rules. Preserve raw state alongside `Printing`, `Paused` and `Status`. Do not infer success from idle or a retained filename. Missing flags should remain unknown.
- Check `LayerID`, `LayersCount`, `PlateID`, `Path` and `started`. DragonFruit accepts progress and remaining-time aliases including `Progress`, `Percent`, `TimeRemain`, `RemainingSec` and `ETA`. Their presence, scale and units need samples. Guard zero layer counts and preserve paused progress.
- **Timing risk.** The [UI][ui] converts `LayerTime` from nanoseconds to seconds. Its [progress code][progress] converts `PrevLayerTime` and `LayerStartTime` from nanoseconds to milliseconds, and treats `started` as epoch seconds. V1 labels raw layer durations as seconds and multiplies them into estimates. Compare against a known job before exposing estimates.
- **Height risk.** V1 divides `CurrentHeight` by 1,000. The [calibration UI][height] displays that value as pulses separately from millimetres. The [timeline][progress] estimates print height from `PlateHeight` and layer fraction. Verify physical position and print height separately.
- **Safety risk.** V1 describes `Covered` as a physical door and recommends pausing when it changes. The upstream [status handler][ui] passes it to [preview blackout logic][preview] and the [cover editor][cover] masks regions of the plate. Do not rely on this field for lid safety. Remove the door automation example in v2 unless independent hardware evidence establishes a real lid signal.

## Analytics and request budget

V1 runs one status request plus 28 sequential metric requests under one ten-second deadline. Only 22 numeric sensor descriptions consume analytics. The other 25 numeric/text sensors and eight binary sensors read or derive values from status. Six requested IDs have no entity consumer.

| V1 IDs | V1 interpretation, see observed corrections above |
| --- | --- |
| 1–6 | Solid area, area count, largest area, speed, cure time, pressure |
| 7, 8, 12, 13 | Inside and outside temperatures, then their targets |
| 10, 17 | Lift height, dynamic wait |
| 18–21 | Vat temperature and target, PTC and AEGIS fan speeds |
| 22–27 | Chamber temperature and target, PTC temperature and target, inlet and outlet VOC |
| 0, 9, 11, 14, 15, 16 | Unused in v1 entities. Layer height, alternate layer time, MCU temperature and target, MCU and UV fan speeds |

The [chart parser][chart] consumes a sequence of samples with `ID` (time divided by 10⁹ for display), `T` (series index) and `V` (value). Its labels are injected into the page separately. OpenAPI describes a generic object. Check the actual JSON and whether the legend aligns with series indices. A count of samples may omit slower series. Never assume that the last record covers every metric.

**V2 baseline.** Keep status independent of optional data. Aim for one status request and, if verified, one bounded analytics request per refresh. Select the newest sample per verified series and expire stale values individually. If batching fails, keep core monitoring operational. Avoid silently returning to 28 requests. Load metadata at setup and request camera frames only when viewed.

## Commands are excluded from discovery

GET requests can change or interrupt a print. Do not crawl links, automatically follow redirects, test command aliases, or retry ambiguous commands. A 200 or 302 response alone does not establish a successful action.

| Operation | Source evidence only |
| --- | --- |
| Start, pause, unpause, stop | [DragonFruit][commands] and [OpenAPI][spec] use GET `/printer/start/{PlateID}`, `/printer/pause`, `/printer/unpause`, `/printer/stop`. DragonFruit also tries `/printer/resume` and `/printer/cancel` as fallbacks. |
| Force stop | [DragonFruit][commands] tries `/printer/force-stop`, several alternatives and even ordinary stop. Never promise emergency-stop behavior from these fallbacks. |
| Auto shutdown, power off, reboot | [NanoDLP UI][shutdown] and [OpenAPI][spec] support GET `/printer/auto-shutdown/{mode}` with `enable` or `disable`, `/printer/off` and `/printer/restart`. V1 defines these. |
| Other writes | [DragonFruit][handlers] uploads plates, edits profiles and deletes files, including via GET. NanoDLP also has GET routes to enable or reset analytics. Exclude all of these from monitoring. |

## Remaining verification

1. Use saved or separately authorized observations to confirm active and paused field combinations, timing, position units and analytics coverage. Never cause a printer state change to obtain a sample.
2. Confirm physical orientation and sustained viewing on a dashboard. Synthetic images verify clockwise rotation and the idle printer check verified decoding.
3. Keep control testing separate from monitoring. Offline tests cover missing fields, stale telemetry and failed optional requests. Never use `Covered` for safety decisions without independent evidence.

[health]: https://github.com/nanodlp/ui/blob/d8f8f77eaaedebb4c37ab1b155851d4e7fddbcb5/templates/printer.html#L84-L100
[handlers]: https://github.com/Open-Resin-Alliance/DragonFruit/blob/2fb3b2421df6aa40660cf643b6093cfcd1f21733/plugins/athena/network/nanodlpHandlers.ts
[rust]: https://github.com/Open-Resin-Alliance/DragonFruit/blob/2fb3b2421df6aa40660cf643b6093cfcd1f21733/plugins/athena/rust/network.rs#L3372-L3396
[presets]: https://github.com/Open-Resin-Alliance/DragonFruit/blob/2fb3b2421df6aa40660cf643b6093cfcd1f21733/plugins/athena/printers/printers.json#L1-L138
[status]: https://github.com/Open-Resin-Alliance/DragonFruit/blob/2fb3b2421df6aa40660cf643b6093cfcd1f21733/plugins/athena/network/nanodlp.ts#L237-L262
[monitor]: https://github.com/Open-Resin-Alliance/DragonFruit/blob/2fb3b2421df6aa40660cf643b6093cfcd1f21733/plugins/athena/network/nanodlpMonitoring.ts#L95-L255
[identity]: https://github.com/Open-Resin-Alliance/DragonFruit/blob/2fb3b2421df6aa40660cf643b6093cfcd1f21733/plugins/athena/network/nanodlpHandlers.ts#L1536-L1619
[machine]: https://github.com/Open-Resin-Alliance/DragonFruit/blob/2fb3b2421df6aa40660cf643b6093cfcd1f21733/plugins/athena/network/nanodlpHandlers.ts#L236-L290
[camera]: https://github.com/Open-Resin-Alliance/DragonFruit/blob/2fb3b2421df6aa40660cf643b6093cfcd1f21733/plugins/athena/network/nanodlpHandlers.ts#L573-L642
[plates]: https://github.com/Open-Resin-Alliance/DragonFruit/blob/2fb3b2421df6aa40660cf643b6093cfcd1f21733/plugins/athena/network/nanodlpHandlers.ts#L699-L767
[commands]: https://github.com/Open-Resin-Alliance/DragonFruit/blob/2fb3b2421df6aa40660cf643b6093cfcd1f21733/plugins/athena/rust/network.rs#L2739-L3088
[orion]: https://github.com/Open-Resin-Alliance/Orion/blob/65bba7a87c8547e5e8fe3aec58b0adeaa2b087d9/lib/api_services/api_services.dart#L26-L217
[spec]: https://github.com/nanodlp/api-docs/blob/4b2800076c1ee4f215fe739fb87be9f7659fade8/swagger.yaml
[analytics]: https://github.com/nanodlp/api-docs/blob/4b2800076c1ee4f215fe739fb87be9f7659fade8/swagger.yaml#L128-L263
[dashboard]: https://github.com/nanodlp/ui/blob/d8f8f77eaaedebb4c37ab1b155851d4e7fddbcb5/templates/analytics.html#L29-L55
[chart]: https://github.com/nanodlp/ui/blob/d8f8f77eaaedebb4c37ab1b155851d4e7fddbcb5/public/js/analytics.js#L106-L190
[ui]: https://github.com/nanodlp/ui/blob/d8f8f77eaaedebb4c37ab1b155851d4e7fddbcb5/public/js/main.js#L628-L691
[timing]: https://github.com/nanodlp/ui/blob/d8f8f77eaaedebb4c37ab1b155851d4e7fddbcb5/public/js/main.js#L702-L721
[progress]: https://github.com/nanodlp/ui/blob/d8f8f77eaaedebb4c37ab1b155851d4e7fddbcb5/public/js/main.js#L827-L865
[height]: https://github.com/nanodlp/ui/blob/d8f8f77eaaedebb4c37ab1b155851d4e7fddbcb5/templates/calibration/z-calibration.html#L23-L30
[preview]: https://github.com/nanodlp/ui/blob/d8f8f77eaaedebb4c37ab1b155851d4e7fddbcb5/public/js/main.js#L905-L928
[cover]: https://github.com/nanodlp/ui/blob/d8f8f77eaaedebb4c37ab1b155851d4e7fddbcb5/templates/plate/cover.html#L6-L32
[shutdown]: https://github.com/nanodlp/ui/blob/d8f8f77eaaedebb4c37ab1b155851d4e7fddbcb5/templates/base.html#L89-L94
