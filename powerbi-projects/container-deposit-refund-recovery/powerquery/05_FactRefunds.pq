// FactRefunds — one row per refund receipt received.
// Dirt handled: 2 impossible dates ("2026-13-05", "2026-02-30") -> null then dropped;
// 1 refund dated after the snapshot (2027-01-12) dropped; 6 duplicate RefundID rows removed;
// 4 orphan refunds whose DepositID is not in FactDeposits kept on purpose (IsMatched = 0,
// ContainerID = "UNMATCHED") so the control desk can chase them.
let
    SnapshotDate = #date(2026, 6, 30),

    Source = Csv.Document(
        File.Contents("data\raw_refund_register.csv"),
        [Delimiter = ",", Columns = 6, Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),

    CleanText = Table.TransformColumns(Promoted, {
        {"RefundID", each Text.Upper(Text.Trim(_)), type text},
        {"DepositID", each Text.Upper(Text.Trim(_)), type text},
        {"PaymentReference", each Text.Upper(Text.Trim(_)), type text},
        {"RefundChannel", each Text.Proper(Text.Trim(_)), type text}
    }),

    Typed = Table.TransformColumnTypes(CleanText, {
        {"RefundDate", type nullable date},
        {"RefundAmount", Currency.Type}
    }),
    FixedDates = Table.ReplaceErrorValues(Typed, {{"RefundDate", null}}),
    ValidDates = Table.SelectRows(FixedDates, each [RefundDate] <> null),
    InPeriod = Table.SelectRows(ValidDates, each [RefundDate] <= SnapshotDate),
    Deduped = Table.Distinct(InPeriod, {"RefundID"}),

    Matched = Table.NestedJoin(
        Deduped, {"DepositID"}, FactDeposits, {"DepositID"}, "Deposit", JoinKind.LeftOuter
    ),
    Expanded = Table.ExpandTableColumn(Matched, "Deposit",
        {"ContainerID", "DepositAmount"}, {"ContainerID", "DepositAmount"}),

    WithMatchedFlag = Table.AddColumn(Expanded, "IsMatched", each
        if [ContainerID] = null then 0 else 1, Int64.Type),
    WithExceptionKey = Table.ReplaceValue(WithMatchedFlag, null, "UNMATCHED",
        Replacer.ReplaceValue, {"ContainerID"}),
    WithRefFlag = Table.AddColumn(WithExceptionKey, "HasPaymentReference", each
        if [PaymentReference] = null or [PaymentReference] = "" then 0 else 1, Int64.Type),
    WithDateKey = Table.AddColumn(WithRefFlag, "RefundDateKey", each
        Date.ToText([RefundDate], "yyyy-MM-dd"), type text),

    Final = Table.SelectColumns(WithDateKey, {
        "RefundID", "DepositID", "ContainerID", "RefundDateKey", "RefundDate", "RefundAmount",
        "PaymentReference", "RefundChannel", "HasPaymentReference", "IsMatched", "DepositAmount"
    })
in
    Final
