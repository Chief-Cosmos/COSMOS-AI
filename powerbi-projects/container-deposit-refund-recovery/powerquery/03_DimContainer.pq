// DimContainer — container register enriched with customer attributes.
// Adds an explicit exception member ContainerID = "UNMATCHED" so refund receipts whose
// DepositID is missing from the deposit ledger have a valid dimension row instead of a blank FK.
let
    Source = Csv.Document(
        File.Contents("data\dim_container.csv"),
        [Delimiter = ",", Columns = 5, Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"ContainerID", type text},
        {"ContainerType", type text},
        {"Carrier", type text},
        {"CustomerID", type text},
        {"IsActive", type text}
    }),
    CleanIDs = Table.TransformColumns(Typed, {
        {"ContainerID", each Text.Upper(Text.Trim(_)), type text},
        {"CustomerID", each Text.Upper(Text.Trim(_)), type text}
    }),
    Deduped = Table.Distinct(CleanIDs, {"ContainerID"}),

    WithCustomer = Table.NestedJoin(
        Deduped, {"CustomerID"}, DimCustomer, {"CustomerID"}, "Customer", JoinKind.LeftOuter
    ),
    Expanded = Table.ExpandTableColumn(WithCustomer, "Customer",
        {"CustomerName", "Segment"}, {"CustomerName", "Segment"}),

    ExceptionRow = #table(
        {"ContainerID", "ContainerType", "Carrier", "CustomerID", "IsActive", "CustomerName", "Segment"},
        {{"UNMATCHED", "Exception", "Unassigned", "UNMATCHED", "No", "Unmatched refunds", "Control"}}
    ),
    Appended = Table.Combine({Expanded, ExceptionRow}),

    Final = Table.SelectColumns(Appended, {
        "ContainerID", "ContainerType", "Carrier", "CustomerID", "IsActive", "CustomerName", "Segment"
    })
in
    Final
