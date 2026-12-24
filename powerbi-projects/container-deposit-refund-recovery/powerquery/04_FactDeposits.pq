// FactDeposits — one row per container deposit paid (deposit ledger).
// Dirt handled: untidy ContainerID keys (spaces / lower case), blank PaymentDate,
// duplicate DepositID. Mirrors build_container_refunds.py :: clean().
let
    Source = Csv.Document(
        File.Contents("data\raw_deposit_ledger.csv"),
        [Delimiter = ",", Columns = 6, Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),

    CleanText = Table.TransformColumns(Promoted, {
        {"DepositID", each Text.Upper(Text.Trim(_)), type text},
        {"ContainerID", each Text.Upper(Text.Trim(_)), type text},
        {"PaymentReference", each Text.Upper(Text.Trim(_)), type text}
    }),

    Typed = Table.TransformColumnTypes(CleanText, {
        {"DepositDate", type date},
        {"PaymentDate", type nullable date},       // blank -> null
        {"DepositAmount", Currency.Type}
    }),
    FixedDates = Table.ReplaceErrorValues(Typed, {{"PaymentDate", null}}),
    NoDupes = Table.Distinct(FixedDates, {"DepositID"}),

    WithPaymentFlag = Table.AddColumn(NoDupes, "HasPaymentDate", each
        if [PaymentDate] = null then 0 else 1, Int64.Type),
    WithDateKey = Table.AddColumn(WithPaymentFlag, "DepositDateKey", each
        Date.ToText([DepositDate], "yyyy-MM-dd"), type text),

    Final = Table.SelectColumns(WithDateKey, {
        "DepositID", "ContainerID", "DepositDateKey", "DepositDate", "PaymentDate",
        "PaymentReference", "DepositAmount", "HasPaymentDate"
    })
in
    Final
