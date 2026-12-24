// DimCustomer — synthetic importer/customer register (Customer A..J labels, no real entities).
let
    Source = Csv.Document(
        File.Contents("data\dim_customer.csv"),
        [Delimiter = ",", Columns = 3, Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"CustomerID", type text},
        {"CustomerName", type text},
        {"Segment", type text}
    }),
    CleanIDs = Table.TransformColumns(Typed, {
        {"CustomerID", each Text.Upper(Text.Trim(_)), type text}
    }),
    Deduped = Table.Distinct(CleanIDs, {"CustomerID"})
in
    Deduped
