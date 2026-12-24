// DimFile — one row per import documentation file (synthetic importer aliases only).
let
    Source = Csv.Document(
        File.Contents("data\dim_file.csv"),
        [Delimiter = ",", Columns = 5, Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"FileID", type text},
        {"ImporterAlias", type text},
        {"CargoMode", type text},
        {"Team", type text},
        {"OpenedDate", type date}
    }),
    Clean = Table.TransformColumns(Typed, {
        {"FileID", each Text.Upper(Text.Trim(_)), type text},
        {"CargoMode", each Text.Proper(Text.Trim(_)), type text},
        {"Team", each Text.Trim(_), type text}
    }),
    Deduped = Table.Distinct(Clean, {"FileID"})
in
    Deduped
