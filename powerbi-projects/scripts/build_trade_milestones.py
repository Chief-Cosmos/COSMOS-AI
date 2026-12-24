"""Mirror the Power Query cleaning for the trade-documentation milestone project, compute KPIs
(DAX mirror), draw schema diagrams and a dashboard preview, and write outputs.

Run:  python powerbi-projects/scripts/build_trade_milestones.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from viz_common import AMBER, BLUE, CORAL, PROJECT_COLORS, TEAL, draw_dashboard, draw_schema

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent / "trade-documentation-milestone-control"
DATA, OUT, DIAG, DASH = PROJECT / "data", PROJECT / "outputs", PROJECT / "diagrams", PROJECT / "dashboard"
for p in (OUT, DIAG, DASH):
    p.mkdir(exist_ok=True)

SNAPSHOT = pd.Timestamp("2026-06-30")
COMPLETED_STATUS = {"COMPLETED", "COMPLETE", "DONE"}
OPEN_STATUS = {"OPEN", "IN PROGRESS", "PENDING", "AWAITING"}


def norm_text(s: pd.Series) -> pd.Series:
    return s.astype(str).str.strip().str.replace(r"\s+", " ", regex=True)


def parse_mixed(s: pd.Series) -> pd.Series:
    s = s.astype(str).str.strip()
    d1 = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
    d2 = pd.to_datetime(s, format="%d/%m/%Y", errors="coerce")
    return d1.fillna(d2)


def clean():
    stats: dict[str, int] = {}
    ms = pd.read_csv(DATA / "dim_milestone.csv")
    ms["_key"] = norm_text(ms["MilestoneName"]).str.upper()
    files = pd.read_csv(DATA / "dim_file.csv")
    files["FileID"] = files["FileID"].str.strip().str.upper()
    files["OpenedDate"] = pd.to_datetime(files["OpenedDate"], format="%Y-%m-%d", errors="coerce")

    raw = pd.read_csv(DATA / "raw_milestone_events.csv", dtype=str, keep_default_na=False)
    raw["EventID"] = raw["EventID"].str.strip()
    raw["FileID"] = raw["FileID"].str.strip().str.upper()
    raw["_ms_key"] = norm_text(raw["MilestoneName"]).str.upper()
    stats["raw_event_rows"] = len(raw)

    dup = raw.duplicated(subset=["EventID"], keep="first")
    stats["duplicate_event_rows_removed"] = int(dup.sum())
    raw = raw[~dup].copy()

    raw["MilestoneNameRaw"] = raw["MilestoneName"]
    raw = raw.drop(columns=["MilestoneName"])
    raw = raw.merge(ms[["MilestoneID", "MilestoneName", "Sequence", "TargetOffsetDays", "OwnerTeam", "_key"]],
                    left_on="_ms_key", right_on="_key", how="left")
    unknown_ms = raw["MilestoneID"].isna()
    stats["rows_with_unknown_milestone"] = int(unknown_ms.sum())
    raw = raw[~unknown_ms].copy()
    raw["Sequence"] = raw["Sequence"].astype(int)
    raw["TargetOffsetDays"] = raw["TargetOffsetDays"].astype(int)

    known_files = set(files["FileID"])
    orphan = ~raw["FileID"].isin(known_files)
    stats["rows_with_unknown_file"] = int(orphan.sum())
    raw = raw[~orphan].copy()

    raw["PlannedDate"] = parse_mixed(raw["PlannedDate"])
    bad_planned = raw["PlannedDate"].isna()
    stats["rows_with_invalid_planned_date"] = int(bad_planned.sum())
    raw = raw[~bad_planned].copy()

    actual_txt = raw["ActualDate"].astype(str).str.strip().str.upper()
    is_blank = actual_txt.isin(["", "N/A", "NA", "TBD"])
    raw["ActualDate"] = pd.to_datetime(raw["ActualDate"].where(~is_blank), format="%Y-%m-%d", errors="coerce")
    raw["IsCompleted"] = raw["ActualDate"].notna().astype(int)

    raw["_status"] = raw["RawStatus"].astype(str).str.strip().str.upper()
    norm_status = np.select([raw["_status"].isin(COMPLETED_STATUS), raw["_status"].isin(OPEN_STATUS)],
                            ["Completed", "Open"], default="Unknown")
    raw["Status"] = norm_status
    stats["rows_with_unknown_status"] = int((norm_status == "Unknown").sum())
    stats["status_date_conflicts"] = int(((norm_status == "Completed") != (raw["IsCompleted"] == 1)).sum())

    raw["PlannedDateKey"] = raw["PlannedDate"].dt.strftime("%Y-%m-%d")
    raw["CompletedDateKey"] = raw["ActualDate"].dt.strftime("%Y-%m-%d")

    f = raw.merge(files[["FileID", "ImporterAlias", "CargoMode", "Team", "OpenedDate"]], on="FileID", how="left")
    f["DaysVariance"] = np.where(
        f["IsCompleted"] == 1,
        (f["ActualDate"] - f["PlannedDate"]).dt.days,
        (SNAPSHOT - f["PlannedDate"]).dt.days,
    ).astype(int)
    f["IsOnTime"] = ((f["IsCompleted"] == 1) & (f["DaysVariance"] <= 0)).astype(int)
    f["IsLateCompleted"] = ((f["IsCompleted"] == 1) & (f["DaysVariance"] > 0)).astype(int)
    f["IsPastDueOpen"] = ((f["IsCompleted"] == 0) & (f["PlannedDate"] < SNAPSHOT)).astype(int)
    f["IsNotYetDue"] = ((f["IsCompleted"] == 0) & (f["PlannedDate"] >= SNAPSHOT)).astype(int)
    stats["event_rows_valid"] = len(f)
    stats["events_completed"] = int(f["IsCompleted"].sum())
    stats["events_open"] = int((f["IsCompleted"] == 0).sum())
    return files, ms, f, stats


def main() -> None:
    files, ms, f, stats = clean()
    comp = f[f["IsCompleted"] == 1]
    opn = f[f["IsCompleted"] == 0]
    late = comp[comp["DaysVariance"] > 0]
    past_due = f[f["IsPastDueOpen"] == 1]

    # cycle time for files with both first and last milestone completed
    piv = comp.pivot_table(index="FileID", columns="MilestoneID", values="ActualDate", aggfunc="first")
    full = piv.dropna(subset=["M1", "M7"])
    cycle = (full["M7"] - full["M1"]).dt.days
    opened_month = files.set_index("FileID")["OpenedDate"].dt.strftime("%b")
    cycle_by_month = cycle.groupby(opened_month.reindex(cycle.index)).mean().reindex(
        ["Jan", "Feb", "Mar", "Apr", "May", "Jun"]).dropna()

    by_ms = comp.groupby(["Sequence", "MilestoneName"]).agg(
        completed=("EventID", "count"), on_time=("IsOnTime", "sum"),
        avg_variance_days=("DaysVariance", "mean")).reset_index().sort_values("Sequence")
    by_ms["on_time_pct"] = (100 * by_ms["on_time"] / by_ms["completed"]).round(1)
    by_ms["avg_variance_days"] = by_ms["avg_variance_days"].round(2)
    by_ms["open_past_due"] = by_ms["MilestoneName"].map(
        past_due.groupby("MilestoneName").size()).fillna(0).astype(int)

    mode = comp.groupby("CargoMode").agg(completed=("EventID", "count"), on_time=("IsOnTime", "sum"))
    mode["on_time_pct"] = (100 * mode["on_time"] / mode["completed"]).round(1)

    kpis = {
        "stats": stats,
        "files_tracked": int(files["FileID"].nunique()),
        "milestones_in_workflow": int(len(ms)),
        "events_completed": int(len(comp)),
        "events_open": int(len(opn)),
        "events_completed_pct": round(100 * len(comp) / len(f), 1),
        "on_time_completed": int(comp["IsOnTime"].sum()),
        "on_time_pct": round(100 * comp["IsOnTime"].mean(), 1),
        "late_completed": int(len(late)),
        "late_completed_pct": round(100 * len(late) / len(comp), 1),
        "early_or_ontime_avg_variance_days": round(float(comp.loc[comp["DaysVariance"] <= 0, "DaysVariance"].mean()), 2),
        "avg_days_late": round(float(late["DaysVariance"].mean()), 1) if len(late) else 0.0,
        "max_days_late": int(late["DaysVariance"].max()) if len(late) else 0,
        "open_past_due": int(len(past_due)),
        "open_past_due_pct": round(100 * len(past_due) / len(opn), 1) if len(opn) else 0.0,
        "open_not_yet_due": int(f["IsNotYetDue"].sum()),
        "files_with_past_due": int(past_due["FileID"].nunique()),
        "files_fully_completed": int(len(cycle)),
        "cycle_time_avg_days": round(float(cycle.mean()), 1),
        "cycle_time_median_days": float(cycle.median()),
        "cycle_time_min_days": int(cycle.min()),
        "cycle_time_max_days": int(cycle.max()),
        "cycle_time_target_days": 20,
        "cycle_time_within_target_pct": round(100 * float((cycle <= 20).mean()), 1),
        "on_time_by_milestone": {
            row["MilestoneName"]: {"on_time_pct": float(row["on_time_pct"]), "completed": int(row["completed"]),
                                   "avg_variance_days": float(row["avg_variance_days"]),
                                   "open_past_due": int(row["open_past_due"])}
            for _, row in by_ms.iterrows()
        },
        "bottleneck_milestone": str(by_ms.sort_values("on_time_pct").iloc[0]["MilestoneName"]),
        "bottleneck_on_time_pct": float(by_ms["on_time_pct"].min()),
        "cycle_time_by_open_month_days": {k: round(float(v), 1) for k, v in cycle_by_month.items()},
        "on_time_by_cargo_mode_pct": {k: float(v) for k, v in mode["on_time_pct"].items()},
        "on_time_pct_monthly": {},
    }

    # monthly on-time % for completed events by month of actual completion
    m_ot = comp.assign(m=comp["ActualDate"].dt.strftime("%b")).groupby("m")["IsOnTime"].mean().mul(100).round(1)
    kpis["on_time_pct_monthly"] = {m: float(m_ot.get(m, 0.0)) for m in ["Jan", "Feb", "Mar", "Apr", "May", "Jun"]}

    (OUT / "kpis.json").write_text(json.dumps(kpis, indent=2), encoding="utf-8")
    by_ms.to_csv(OUT / "on_time_by_milestone.csv", index=False)
    pd.DataFrame({"month": cycle_by_month.index, "avg_cycle_days": cycle_by_month.round(1).values}).to_csv(
        OUT / "cycle_time_by_open_month.csv", index=False)

    f[["EventID", "FileID", "MilestoneID", "MilestoneName", "Sequence", "OwnerTeam",
       "ImporterAlias", "CargoMode", "Team", "PlannedDateKey", "PlannedDate",
       "CompletedDateKey", "ActualDate", "IsCompleted", "DaysVariance", "IsOnTime",
       "IsLateCompleted", "IsPastDueOpen", "IsNotYetDue"]].to_csv(OUT / "fact_milestone_event_clean.csv", index=False)
    past_due.sort_values("DaysVariance", ascending=False)[
        ["FileID", "MilestoneName", "PlannedDate", "DaysVariance", "OwnerTeam", "CargoMode", "Team"]
    ].to_csv(OUT / "open_past_due_exceptions.csv", index=False)

    # ---- schema diagrams
    draw_schema(
        tables=[
            {"name": "DimDate", "x": 3, "y": 95, "w": 23, "color": BLUE,
             "cols": ["*DateKey (PK)", "Date", "Year", "Quarter", "Month", "MonthName"]},
            {"name": "DimMilestone", "x": 72, "y": 95, "w": 25, "color": PROJECT_COLORS[4],
             "cols": ["*MilestoneID (PK)", "MilestoneName", "Sequence", "TargetOffsetDays", "OwnerTeam"]},
            {"name": "DimFile", "x": 3, "y": 46, "w": 24, "color": TEAL,
             "cols": ["*FileID (PK)", "ImporterAlias", "CargoMode", "Team", "OpenedDate"]},
            {"name": "FactMilestoneEvent", "x": 37, "y": 93, "w": 30, "color": AMBER,
             "cols": ["*EventID (PK)", "FileID (FK)", "MilestoneID (FK)", "PlannedDateKey (FK)",
                      "CompletedDateKey (FK)", "PlannedDate", "ActualDate", "DaysVariance", "IsOnTime"]},
        ],
        relationships=[
            ("DimDate", "FactMilestoneEvent", "", "right", "left", 0.5, 0.72),
            ("DimMilestone", "FactMilestoneEvent", "", "left", "right", 0.5, 0.5),
            ("DimFile", "FactMilestoneEvent", "", "right", "left", 0.5, 0.22),
        ],
        title="Star schema — trade documentation milestone control",
        subtitle="One fact row per file and milestone; PlannedDateKey is the active date relationship.",
        note="Synthetic data. CompletedDateKey is an inactive relationship (DAX uses USERELATIONSHIP); flags: IsLateCompleted, IsPastDueOpen, IsNotYetDue.",
        out_path=DIAG / "star_schema.png",
    )
    draw_schema(
        tables=[
            {"name": "importer", "x": 3, "y": 95, "w": 22, "color": BLUE,
             "cols": ["*importer_id (PK)", "importer_alias", "segment"]},
            {"name": "file", "x": 28, "y": 95, "w": 24, "color": TEAL,
             "cols": ["*file_id (PK)", "importer_id (FK)", "cargo_mode", "team", "opened_date"]},
            {"name": "milestone", "x": 76, "y": 95, "w": 21, "color": PROJECT_COLORS[4],
             "cols": ["*milestone_id (PK)", "milestone_name", "sequence", "target_offset_days", "owner_team"]},
            {"name": "milestone_event", "x": 40, "y": 48, "w": 27, "color": AMBER,
             "cols": ["*event_id (PK)", "file_id (FK)", "milestone_id (FK)", "planned_date", "actual_date", "source_status"]},
        ],
        relationships=[
            ("importer", "file", "1 -> *", "right", "left"),
            ("file", "milestone_event", "1 -> *", "bottom", "top"),
            ("milestone", "milestone_event", "1 -> *", "left", "right"),
        ],
        title="Operational normal schema (3NF) — source system",
        subtitle="Importers, files, a shared milestone dictionary and the event log; no variance or on-time flags are stored.",
        note="The reporting star schema is built from this source in Power Query; variance and flags are calculated columns/measures.",
        out_path=DIAG / "normal_schema.png",
    )

    # ---- dashboard preview
    ms_labels = by_ms["MilestoneName"].tolist()
    short = {"File opened": "File opened", "Pre-arrival documents received": "Docs received",
             "Documentation review complete": "Review complete", "Duty and tax assessment": "Duty assessment",
             "Customs entry lodged": "Entry lodged", "Terminal release": "Terminal release",
             "Container delivered": "Delivered"}
    ms_labels_short = [short.get(n, n) for n in ms_labels]
    ms_rates = by_ms["on_time_pct"].tolist()
    bottleneck = kpis["bottleneck_milestone"]
    draw_dashboard(
        title="Trade documentation milestone control — synthetic demo",
        subtitle="64 import files × 7 milestones · Jan–Jun 2026 · snapshot 30 Jun 2026 · all data synthetic",
        kpis=[
            ("On-time completion", f"{kpis['on_time_pct']:.1f}%",
             f"{kpis['on_time_completed']} of {kpis['events_completed']} completed events", TEAL),
            ("Avg days late", f"{kpis['avg_days_late']:.1f}",
             f"late events; max {kpis['max_days_late']} days", AMBER),
            ("Open milestones", f"{kpis['events_open']}",
             f"{kpis['open_past_due']} past due across {kpis['files_with_past_due']} files", CORAL),
            ("Avg cycle time", f"{kpis['cycle_time_avg_days']:.1f} days",
             f"file opened → delivered (target 20)", BLUE),
        ],
        panels=[
            {"type": "barh", "title": "On-time completion by milestone (%)",
             "labels": ms_labels_short, "values": ms_rates,
             "colors": [CORAL if n == bottleneck else TEAL for n in ms_labels],
             "value_fmt": "{:.0f}%"},
            {"type": "line", "title": "Avg cycle time by file start month (days)",
             "labels": list(cycle_by_month.index), "values": [round(float(v), 1) for v in cycle_by_month.values],
             "color": BLUE, "ylabel": "days"},
        ],
        footer=("Synthetic data only (seed 21). On-time = completed on or before planned date; open items count as past due when planned date is before the snapshot. "
                "Full figures in outputs/kpis.json."),
        out_path=DASH / "dashboard_preview.png",
    )

    print(json.dumps({k: v for k, v in kpis.items() if not isinstance(v, dict)}, indent=2))
    print("stats:", stats)
    print(by_ms.to_string(index=False))
    print("cycle by month:", kpis["cycle_time_by_open_month_days"])
    print("mode:", kpis["on_time_by_cargo_mode_pct"])
    print("monthly on-time:", kpis["on_time_pct_monthly"])


if __name__ == "__main__":
    main()
