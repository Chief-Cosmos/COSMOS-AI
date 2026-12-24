// DimDate — calendar dimension for the cold-chain model (synthetic, Jan–Mar 2026).
// Adjust the file path (or use a Power BI parameter) when loading in Power BI Desktop.
let
    Source = Csv.Document(
        File.Contents("data\dim_date.csv"),
        [Delimiter = ",", Columns = 8, Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"DateKey", type text},
        {"Date", type date},
        {"Year", Int64.Type},
        {"Quarter", type text},
        {"Month", Int64.Type},
        {"MonthName", type text},
        {"WeekOfYear", Int64.Type},
        {"WeekLabel", type text}
    })
in
    Typed
