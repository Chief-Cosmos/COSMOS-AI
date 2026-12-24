// DimSensor — logger/sensor register (synthetic).
let
    Source = Csv.Document(
        File.Contents("data\dim_sensor.csv"),
        [Delimiter = ",", Columns = 4, Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"SensorID", type text},
        {"SensorModel", type text},
        {"CalibrationDueDate", type date},
        {"IsActive", type text}
    }),
    CleanIDs = Table.TransformColumns(Typed, {
        {"SensorID", each Text.Upper(Text.Trim(_)), type text},
        {"IsActive", each Text.Proper(Text.Trim(_)), type text}
    }),
    Deduped = Table.Distinct(CleanIDs, {"SensorID"})
in
    Deduped
