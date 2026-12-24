// DimDate — calendar dimension for the container deposit/refund model (synthetic, Jan–Jul 2026).
let
    Source = Csv.Document(
        File.Contents("data\dim_date.csv"),
        [Delimiter = ",", Columns = 7, Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"DateKey", type text},
        {"Date", type date},
        {"Year", Int64.Type},
        {"Quarter", type text},
        {"Month", Int64.Type},
        {"MonthName", type text},
        {"WeekOfYear", Int64.Type}
    })
in
    Typed
