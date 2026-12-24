// DimMilestone — shared milestone dictionary (7 stages) plus a normalised join key.
// _MsKey is used only by the FactMilestoneEvent load; hide it in Report/Model view.
let
    Source = Csv.Document(
        File.Contents("data\dim_milestone.csv"),
        [Delimiter = ",", Columns = 5, Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"MilestoneID", type text},
        {"MilestoneName", type text},
        {"Sequence", Int64.Type},
        {"TargetOffsetDays", Int64.Type},
        {"OwnerTeam", type text}
    }),
    WithKey = Table.AddColumn(Typed, "_MsKey", each
        Text.Upper(Text.Trim([MilestoneName])), type text)
in
    WithKey
