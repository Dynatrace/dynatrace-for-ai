# Plan: metric rules

The metric rules a plan needs: key naming, type, unit, histogram rows. This is an excerpt of the `metrics` reference of `dt-extension-development`, which owns the full rules (calculated metrics, dimension keys, feature sets, Grail key spelling, DQL patterns). If the two differ, that reference wins; the unit table below is checked against it.

## Keys

Dot-delimited, hierarchical, general to specific: `{technology}.{subsystem}.{measurement}`, e.g. `redis.memory.used`.

- `lower_snake_case` within a segment; no colon or other special character (Prometheus `tech:metric` maps colons to dots).
- No unit, dimension value or datasource name in the key. Singular for one thing, plural for counting a list, instead of a `.count` suffix.
- Name the key for what is measured, not what the source calls it: drop a Prometheus `_total` that is not a total, and a `_seconds` that is really milliseconds.
- Reserved: `dt.*`, `dt.sfm.*`; suffixes `*.dist`, `*.distribution`, `*.stat`, `*.stats`, `*.hist`, `*.histogram`, `*.sketch`, `*.summary`.
- Histogram-derived keys are dictated by ingest and exempt from the separator rules; the base key must still comply. A metadata extension records keys verbatim as ingested.
- Never rename a key after ingestion.

## Types

| `metric.type` | Meaning |
|---|---|
| `gauge` | State of a resource (CPU, free space) |
| `count` | Number of events in a timeslot, or sum of event measurements |
| `histogram` | Bucketed observations. Extension datasource that supports it: Prometheus |
| `summary`, `distribution` | Reserved; never plan them |

## Units

`metadata.unit` is a closed, case-sensitive enum. Anything else fails validation. Ingest-protocol identifiers (lowercase `byte`, `second`) are a different vocabulary and are not valid here.

| Group | Values |
|---|---|
| Time | `NanoSecond`, `MicroSecond`, `MilliSecond`, `Second`, `Minute`, `Hour`, `Day`, `Week`, `Month`, `Year`, `SquaredSecond` |
| Rate / frequency | `Hertz`, `PerSecond`, `PerMinute`, `PerHour`, `MilliSecondPerMinute`, `NanoSecondPerMinute` |
| Data size, bits | `Bit`, `KiloBit`, `KibiBit`, `MegaBit`, `MebiBit`, `GigaBit`, `GibiBit` |
| Data size, bytes | `Byte`, `KiloByte`, `KibiByte`, `MegaByte`, `MebiByte`, `GigaByte`, `GibiByte` |
| Throughput, bits | `BitPerSecond`, `BitPerMinute`, `BitPerHour`, and `{Kilo,Kibi,Mega,Mebi,Giga,Gibi}BitPer{Second,Minute,Hour}` |
| Throughput, bytes | `BytePerSecond`, `BytePerMinute`, `BytePerHour`, and `{Kilo,Kibi,Mega,Mebi,Giga,Gibi}BytePer{Second,Minute,Hour}` |
| Proportion | `Ratio`, `Percent`, `Promille` |
| Counting and compute | `Count`, `Cores`, `MilliCores`, `MSU`, `Pixel`, `State` |
| Length | `Metre`, `Inch`, `Foot`, `Yard`, `Mile` |
| Area | `SquareMetre`, `SquareInch`, `SquareFoot`, `SquareYard`, `SquareMile` |
| Volume | `CubicMetre`, `CubicInch`, `CubicFoot`, `Litre` |
| Mass | `Kilogram`, `Gram`, `Tonne`, `Pound` |
| Force and pressure | `Newton`, `PoundForce`, `Pascal`, `KiloPascal`, `PoundForcePerSquareInch`, `Bar` |
| Energy and power | `Joule`, `Watt`, `WattHour`, `KiloWattHour` |
| Electrical and signal | `Ampere`, `Volt`, `Ohm`, `Decibel`, `DecibelMilliWatt` |
| Speed and acceleration | `MetrePerSecond`, `MetrePerHour`, `KiloMetrePerHour`, `MetrePerSecondSquared`, `FootPerSecondSquared` |
| Temperature | `Kelvin`, `Celsius`, `Fahrenheit`, `Rankine` |
| Other SI base | `Mole`, `Candela` |
| Currency | `UnitedStatesDollar`, `Euro`, `BritishPound`, `AustralianDollar`, `CanadianDollar`, `SwissFranc`, `ChineseYuan` |
| Fallback | `Unspecified` |

Choosing:

- `Unspecified` is the only fallback; `NotApplicable` is not in the enum. Prefer `Count` or `Ratio` over `Unspecified` when either fits.
- Decimal and binary prefixes differ: `KiloByte` = 1000, `KibiByte` = 1024. Most memory/disk figures are binary.
- Declare the unit the source emits, not a prettier one. Dynatrace rescales for display; `MegaByte` on a byte-valued series is wrong by 10^6.
- `Ratio` is 0-1, `Percent` is 0-100. Check the sampled magnitude; this is the most common unit error.
- `State` is for enumerated status values (SNMP `ifOperStatus`, up/down), not any small number. A 0/1 status metric is `State`, else `Unspecified`. A dimensionless OTLP `unit: "1"` is `Unspecified`, or `Ratio` if it is a proportion.

## Histogram rows

A `histogram` row is one plan row that becomes three ingested series: `{key}_count` (`Count`), `{key}_sum.count` (the row's unit) and `{key}_bucket.count` (`Count`). The base key is never ingested. The plan records the base key once, typed `histogram`, with the unit of the observed value; the derived keys are not in the table. Note whether bucket ingestion is enabled: it is off by default and is a setting for whoever configures the extension.

- The three derived keys above are the classic spelling and the default. **Platform (Grail) files: checked in one case only.** On one tenant scraping Istio, a metadata extension's Prometheus histograms exist as bare `{key}_bucket`, `{key}_count` and `{key}_sum`, with no `.count` form. A histogram declared by a datasource extension's `metrics:` block was not checked. Before a platform artifact depends on a derived key, confirm the spelling on a tenant that holds the data, and say so in the plan if it is unverified.
