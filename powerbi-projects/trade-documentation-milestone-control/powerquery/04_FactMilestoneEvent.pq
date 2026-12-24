// FactMilestoneEvent — one row per file × milestone.
// Cleans status variants, dedupes EventID, drops unknown milestones and orphan FileIDs,
// parses mixed planned-date formats, treats blank / N/A / NA / TBD actual dates as not
// completed, and derives schedule flags against the 30 Jun 2026 snapshot.
// Mirrors build_trade_milestones.py :: clean().
let
    SnapshotDate = #date(2026, 6, 30),

    Source = Csv.Document(
        File.Contents("data\raw_milestone_events.csv"),
        [Delimiter = ",", Columns = 6, Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),

    CleanText = Table.TransformColumns(Promoted, {
        {"EventID", each Text.Upper(Text.Trim(_)), type text},
        {"FileID", each Text.Upper(Text.Trim(_)), type text},
        {"MilestoneName", each Text.Upper(Text.Trim(_)), type text},
        {"RawStatus", each Text.Upper(Text.Trim(_)), type text}
    }),
    WithKey = Table.AddColumn(CleanText, "_MsKey", each [MilestoneName], type text),

    // 6 exact duplicate EventIDs are removed (keep first)
    Deduped = Table.Distinct(WithKey, {"EventID"}),

    // inner join drops the 2 milestone names that are not in DimMilestone
    WithMilestone = Table.NestedJoin(
        Deduped, {"_MsKey"}, DimMilestone, {"_MsKey"}, "Milestone", JoinKind.Inner
    ),
    ExpandedMs = Table.ExpandTableColumn(WithMilestone, "Milestone",
        {"MilestoneID", "MilestoneName", "Sequence", "OwnerTeam"},
        {"MilestoneID", "MilestoneNameDim", "Sequence", "OwnerTeam"}),
    DroppedMs = Table.RemoveColumns(ExpandedMs, {"MilestoneName", "_MsKey"}),

    // inner join drops the 4 orphan rows whose FileID is not in DimFile
    WithFile = Table.NestedJoin(
        DroppedMs, {"FileID"}, DimFile, {"FileID"}, "File", JoinKind.Inner
    ),
    ExpandedFile = Table.ExpandTableColumn(WithFile, "File",
        {"ImporterAlias", "CargoMode", "Team", "OpenedDate"},
        {"ImporterAlias", "CargoMode", "Team", "OpenedDate"}),

    // planned date: ISO first, then dd/MM/yyyy (mix injected in the raw extract)
    WithPlanned = Table.AddColumn(ExpandedFile, "PlannedDate", each
        let t = Text.Trim([PlannedDate])
        in try Date.FromText(t, [Format = "yyyy-MM-dd", Culture = "en-GB"])
           otherwise try Date.FromText(t, [Format = "dd/MM/yyyy", Culture = "en-GB"])
           otherwise null, type nullable date),
    ValidPlanned = Table.SelectRows(WithPlanned, each [PlannedDate] <> null),

    // actual date: "", "N/A", "NA", "TBD" mean the milestone is still open
    WithActual = Table.AddColumn(ValidPlanned, "ActualDateClean", each
        let t = Text.Upper(Text.Trim(if [ActualDate] = null then "" else Text.From([ActualDate])))
        in if List.Contains({"", "N/A", "NA", "TBD"}, t) then null
           else try Date.FromText(t, [Format = "yyyy-MM-dd", Culture = "en-GB"])
                otherwise null, type nullable date),

    // RawStatus variants: Completed / completed / COMPLETE / Done -> Completed;
    // Open / In Progress / Pending / Awaiting -> Open
    WithStatus = Table.AddColumn(WithActual, "Status", each
        let s = Text.Upper(Text.Trim(if [RawStatus] = null then "" else [RawStatus]))
        in if List.Contains({"COMPLETED", "COMPLETE", "DONE"}, s) then "Completed"
           else if List.Contains({"OPEN", "IN PROGRESS", "PENDING", "AWAITING"}, s) then "Open"
           else "Unknown", type text),

    WithCompleted = Table.AddColumn(WithStatus, "IsCompleted", each
        if [ActualDateClean] = null then 0 else 1, Int64.Type),

    // completed: actual - planned; open: snapshot - planned (positive = days past due)
    WithVariance = Table.AddColumn(WithCompleted, "DaysVariance", each
        if [IsCompleted] = 1 then Duration.Days([ActualDateClean] - [PlannedDate])
        else Duration.Days(SnapshotDate - [PlannedDate]), Int64.Type),

    WithOnTime = Table.AddColumn(WithVariance, "IsOnTime", each
        if [IsCompleted] = 1 and [DaysVariance] <= 0 then 1 else 0, Int64.Type),
    WithLate = Table.AddColumn(WithOnTime, "IsLateCompleted", each
        if [IsCompleted] = 1 and [DaysVariance] > 0 then 1 else 0, Int64.Type),
    WithPastDue = Table.AddColumn(WithLate, "IsPastDueOpen", each
        if [IsCompleted] = 0 and [PlannedDate] < SnapshotDate then 1 else 0, Int64.Type),
    WithNotDue = Table.AddColumn(WithPastDue, "IsNotYetDue", each
        if [IsCompleted] = 0 and [PlannedDate] >= SnapshotDate then 1 else 0, Int64.Type),

    WithPlannedKey = Table.AddColumn(WithNotDue, "PlannedDateKey", each
        Date.ToText([PlannedDate], "yyyy-MM-dd"), type text),
    WithCompletedKey = Table.AddColumn(WithPlannedKey, "CompletedDateKey", each
        if [ActualDateClean] = null then null else Date.ToText([ActualDateClean], "yyyy-MM-dd"), type text),

    Final = Table.SelectColumns(WithCompletedKey, {
        "EventID", "FileID", "MilestoneID", "Sequence", "OwnerTeam",
        "ImporterAlias", "CargoMode", "Team", "OpenedDate",
        "PlannedDateKey", "PlannedDate", "CompletedDateKey", "ActualDateClean",
        "Status", "IsCompleted", "DaysVariance", "IsOnTime", "IsLateCompleted",
        "IsPastDueOpen", "IsNotYetDue"
    })
in
    Final
