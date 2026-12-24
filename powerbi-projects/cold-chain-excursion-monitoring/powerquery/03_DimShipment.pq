// DimShipment — denormalised shipment register (lane, product and temperature band attributes).
let
    Source = Csv.Document(
        File.Contents("data\dim_shipment.csv"),
        [Delimiter = ",", Columns = 12, Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"ShipmentID", type text},
        {"LaneName", type text},
        {"Origin", type text},
        {"Destination", type text},
        {"ProductClass", type text},
        {"SetpointBand", type text},
        {"LowerBoundC", type number},
        {"UpperBoundC", type number},
        {"SensorID", type text},
        {"ShipDate", type date},
        {"DurationDays", Int64.Type},
        {"ExpectedReadings", Int64.Type}
    }),
    CleanIDs = Table.TransformColumns(Typed, {
        {"ShipmentID", each Text.Upper(Text.Trim(_)), type text},
        {"SensorID", each Text.Upper(Text.Trim(_)), type text}
    }),
    Deduped = Table.Distinct(CleanIDs, {"ShipmentID"})
in
    Deduped
