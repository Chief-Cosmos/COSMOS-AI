# Data model — cold-chain excursion monitoring

All entity names and rows are synthetic. Model built in Power BI Desktop from the
cleaned queries in `../powerquery/`; the Python mirror is `../../scripts/build_cold_chain.py`.

## Grain and keys

| Table | Grain | Key | Notes |
|---|---|---|---|
| `DimDate` | one day (1 Jan – 31 Mar 2026) | `DateKey` (text `yyyy-MM-dd`) | relationship to fact uses `DateKey` |
| `DimSensor` | one logger | `SensorID` | includes `CalibrationDueDate` |
| `DimShipment` | one shipment | `ShipmentID` | denormalised: lane, product, temperature band |
| `Fact_SensorReading` | one 4-hourly reading | `ReadingID` | `DateKey`, `ShipmentID`, `SensorID` are foreign keys |

## Star schema (reporting)

`diagrams/star_schema.png`

```
DimDate ────────< Fact_SensorReading >──────── DimSensor
                         ^
                         │
                    DimShipment
```

- Single-direction, one-to-many relationships from each dimension to `Fact_SensorReading`.
- `DimDate[DateKey]` → `Fact_SensorReading[DateKey]`
- `DimSensor[SensorID]` → `Fact_SensorReading[SensorID]` (the logged sensor)
- `DimShipment[ShipmentID]` → `Fact_SensorReading[ShipmentID]`
- No fact-to-fact or dimension-to-dimension relationships; no bidirectional cross-filtering.
- `Fact_SensorReading` carries denormalised `LaneName`, `ProductClass`, `LowerBoundC`, `UpperBoundC`
  for row-level band checks and quick filtering; use `DimShipment` / `DimSensor` for drill and
  attribute analysis to keep filter context consistent.

## Normal schema (source system, 3NF)

`diagrams/normal_schema.png`

The operational source is normalised: `lane`, `product`, `shipment`, `sensor`,
`logger_assignment` and `temperature_reading`. The logger-assignment bridge resolves the
many-to-many relationship between shipments and sensors; derived flags (`IsExcursion`,
`ReadingQualityFlag`) are not stored in the source. The reporting star is derived in Power Query.

## Cleaning and data quality (mirror of `build_cold_chain.py`)

| Step | Result |
|---|---|
| Raw rows | 1,928 |
| Duplicate `ReadingID` removed | 5 |
| Readings for unknown shipments removed (inner join) | 3 |
| Clean rows | 1,920 |
| `SensorFault` + `MissingTemp` | 10 + 29 = 39 (2.03%) |
| Valid readings | 1,881 |
| Excursion readings (valid, outside band) | 72 (3.83% of valid) |

Injected dirt: `MISSING_TEMP` with `TempC = "N/A"`, `SENSOR_FAULT` rows, mixed-case/padded
`SensorID` and `RawQuality` values, 5 duplicate readings, 3 readings for shipment `SHP-999`.

## Measures (`../dax/measures.dax`)

| Measure | Definition | Value (all data) |
|---|---|---|
| `Valid Readings` | rows with `ReadingQualityFlag = "Valid"` | 1,881 |
| `Excursion Readings` | rows with `IsExcursion = TRUE()` | 72 |
| `Excursion Rate %` | excursion ÷ valid readings | 3.83% |
| `Invalid Reading Rate %` | non-valid ÷ all clean rows | 2.03% |
| `Shipments Monitored` | distinct `ShipmentID` | 32 |
| `Shipments With Excursion` | distinct shipments with an excursion | 26 (81.2%) |
| `Shipment Excursion Rate %` | with excursion ÷ monitored | 81.2% |

## Conventions and limitations

- A `SensorFault` or `MissingTemp` row is **never** counted as an excursion; it is reported in
  the invalid-reading rate so quality problems are not hidden inside the excursion rate.
- `Excursion Rate %` is weighted by reading count; `Shipment Excursion Rate %` is weighted by
  shipment. They answer different questions and will not match.
- `DimShipment` is intentionally denormalised in the star; changes to lane or product attributes
  must happen in the register, not the fact.
- Calibration due dates are reference attributes only; the demo does not model sensor drift.
