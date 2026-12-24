// FactSensorReading — clean, flag and enrich the raw 4-hourly logger readings.
// Mirrors powerbi-projects/scripts/build_cold_chain.py :: clean().
//
// Cleaning steps (synthetic dirt is injected by gen_cold_chain.py):
//   1. trim / upper-case identifiers
//   2. parse ReadingTimestamp (ISO) and TempC ("N/A" -> null)
//   3. drop duplicate ReadingIDs (keep first)
//   4. flag SensorFault / MissingTemp / Valid
//   5. inner join DimShipment (drops readings for unknown shipments)
//   6. IsExcursion only for Valid readings outside the product temperature band
let
    Source = Csv.Document(
        File.Contents("data\fact_sensor_reading_raw.csv"),
        [Delimiter = ",", Columns = 7, Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),

    CleanText = Table.TransformColumns(Promoted, {
        {"ReadingID", each Text.Upper(Text.Trim(_)), type text},
        {"ShipmentID", each Text.Upper(Text.Trim(_)), type text},
        {"SensorID", each Text.Upper(Text.Trim(_)), type text},
        {"RawQuality", each Text.Upper(Text.Trim(_)), type text}
    }),

    Parsed = Table.TransformColumns(CleanText, {
        {"ReadingTimestamp", each
            try DateTime.FromText(Text.Trim(_), [Format = "yyyy-MM-dd HH:mm", Culture = "en-GB"])
            otherwise null, type nullable datetime},
        {"TempC", each
            let t = Text.Upper(Text.Trim(if _ = null then "" else Text.From(_)))
            in if List.Contains({"", "N/A", "NA"}, t) then null
               else try Number.FromText(t, "en-US") otherwise null, type nullable number}
    }),

    Deduped = Table.Distinct(Parsed, {"ReadingID"}),

    WithQuality = Table.AddColumn(Deduped, "ReadingQualityFlag", each
        if [RawQuality] = "SENSOR_FAULT" then "SensorFault"
        else if [TempC] = null then "MissingTemp"
        else "Valid", type text),

    Merged = Table.NestedJoin(
        WithQuality, {"ShipmentID"}, DimShipment, {"ShipmentID"}, "Shipment", JoinKind.Inner
    ),
    Expanded = Table.ExpandTableColumn(Merged, "Shipment",
        {"LaneName", "ProductClass", "LowerBoundC", "UpperBoundC"},
        {"LaneName", "ProductClass", "LowerBoundC", "UpperBoundC"}),

    WithExcursion = Table.AddColumn(Expanded, "IsExcursion", each
        [ReadingQualityFlag] = "Valid"
        and ([TempC] < [LowerBoundC] or [TempC] > [UpperBoundC]), type logical),

    WithDateKey = Table.AddColumn(WithExcursion, "DateKey", each
        Date.ToText([ReadingTimestamp], "yyyy-MM-dd"), type text),

    Final = Table.SelectColumns(WithDateKey, {
        "ReadingID", "ShipmentID", "SensorID", "DateKey", "ReadingTimestamp",
        "TempC", "RawQuality", "ReadingQualityFlag", "IsExcursion",
        "LaneName", "ProductClass", "LowerBoundC", "UpperBoundC"
    })
in
    Final
