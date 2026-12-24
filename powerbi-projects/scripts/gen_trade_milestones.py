"""Generate synthetic trade-documentation milestone data (all data is fake).

Writes raw CSVs to powerbi-projects/trade-documentation-milestone-control/data/.
Run from the repository root:  python powerbi-projects/scripts/gen_trade_milestones.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

SEED = 21
rng = np.random.default_rng(SEED)
HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "trade-documentation-milestone-control" / "data"
DATA.mkdir(parents=True, exist_ok=True)

SNAPSHOT = pd.Timestamp("2026-06-30")
START = pd.Timestamp("2026-01-05")
END = pd.Timestamp("2026-06-22")
N_FILES = 64

# ------------------------------------------------------------------ dimensions
dates = pd.date_range("2026-01-01", "2026-07-31", freq="D")
pd.DataFrame({
    "DateKey": dates.strftime("%Y-%m-%d"),
    "Date": dates.strftime("%Y-%m-%d"),
    "Year": dates.year,
    "Quarter": "Q" + dates.quarter.astype(str),
    "Month": dates.month,
    "MonthName": dates.strftime("%b"),
    "WeekOfYear": dates.isocalendar().week.astype(int),
}).to_csv(DATA / "dim_date.csv", index=False)

MILESTONES = [
    ("M1", "File opened", 1, 0, "Operations"),
    ("M2", "Pre-arrival documents received", 2, 4, "Documentation"),
    ("M3", "Documentation review complete", 3, 7, "Compliance"),
    ("M4", "Duty and tax assessment", 4, 10, "Finance"),
    ("M5", "Customs entry lodged", 5, 13, "Brokerage"),
    ("M6", "Terminal release", 6, 17, "Operations"),
    ("M7", "Container delivered", 7, 20, "Operations"),
]
dim_milestone = pd.DataFrame(MILESTONES, columns=["MilestoneID", "MilestoneName", "Sequence", "TargetOffsetDays", "OwnerTeam"])
dim_milestone.to_csv(DATA / "dim_milestone.csv", index=False)

# ------------------------------------------------------------------ files
# half the files start Jan-Apr, half May 1 - Jun 22, so the recent cohort still has open stages at the snapshot
MAY = pd.Timestamp("2026-05-01")
APR_END = pd.Timestamp("2026-04-30")
early = START + pd.to_timedelta(rng.integers(0, (APR_END - START).days + 1, N_FILES // 2), unit="D")
late = MAY + pd.to_timedelta(rng.integers(0, (END - MAY).days + 1, N_FILES - N_FILES // 2), unit="D")
start_dates = np.sort(np.concatenate([early.to_numpy(), late.to_numpy()]))
file_ids = [f"IMP-2026-{i:03d}" for i in range(1, N_FILES + 1)]
dim_file = pd.DataFrame({
    "FileID": file_ids,
    "ImporterAlias": [f"Importer {int(v):02d}" for v in rng.integers(1, 13, N_FILES)],
    "CargoMode": rng.choice(["Sea freight", "Air freight"], N_FILES, p=[0.72, 0.28]),
    "Team": rng.choice(["Team A", "Team B", "Team C"], N_FILES),
    "OpenedDate": pd.to_datetime(start_dates).strftime("%Y-%m-%d"),
})
dim_file.to_csv(DATA / "dim_file.csv", index=False)

# ------------------------------------------------------------------ milestone events
rows = []
evt_seq = 0
disrupted = set(rng.choice(N_FILES, int(round(N_FILES * 0.24)), replace=False).tolist())
for fi in range(N_FILES):
    start = pd.Timestamp(start_dates[fi])
    prev_actual = None
    extra_roll = int(rng.integers(0, 7)) if fi in disrupted else 99
    for j, (mid, mname, seq, offset, owner) in enumerate(MILESTONES):
        planned = start + pd.Timedelta(days=offset)
        noise = int(round(rng.normal(-0.6, 2.3)))
        extra = int(rng.integers(5, 13)) if j >= extra_roll else 0
        cand = planned + pd.Timedelta(days=noise + extra)
        if prev_actual is not None and cand < prev_actual:
            cand = prev_actual
        evt_seq += 1
        if cand <= SNAPSHOT:
            actual_str = cand.strftime("%Y-%m-%d")
            raw_status = str(rng.choice(["Completed", "completed", "COMPLETE", "Done"], p=[0.80, 0.10, 0.05, 0.05]))
            prev_actual = cand
        else:
            actual_str = str(rng.choice(["", "N/A", "TBD", ""], p=[0.55, 0.25, 0.05, 0.15]) or "")
            raw_status = str(rng.choice(["Open", "In Progress", "Pending", "Awaiting"], p=[0.50, 0.25, 0.15, 0.10]))
            prev_actual = None if prev_actual is None else prev_actual  # subsequent planned are later
        rows.append({
            "EventID": f"EVT-{evt_seq:05d}",
            "FileID": file_ids[fi],
            "MilestoneName": mname,
            "PlannedDate": planned.strftime("%Y-%m-%d"),
            "ActualDate": actual_str,
            "RawStatus": raw_status,
            "_planned": planned,
        })

raw = pd.DataFrame(rows)

# milestone-name variants (case / whitespace) on ~6% of rows
var_idx = rng.choice(raw.index.to_numpy(), int(len(raw) * 0.06), replace=False)
for k in var_idx:
    nm = raw.at[k, "MilestoneName"]
    raw.at[k, "MilestoneName"] = str(rng.choice([nm.lower(), nm.upper(), " " + nm + " "]))

# a handful of planned dates entered in dd/mm/yyyy (only days > 12 so they cannot be ISO)
cand_idx = [k for k in raw.index if raw.at[k, "_planned"].day > 12]
for k in rng.choice(cand_idx, 10, replace=False):
    raw.at[k, "PlannedDate"] = raw.at[k, "_planned"].strftime("%d/%m/%Y")

raw = raw.drop(columns=["_planned"])

# 4 orphan event rows (unknown FileID)
orphans = pd.DataFrame([
    {"EventID": "EVT-90001", "FileID": "IMP-2026-999", "MilestoneName": "Terminal release", "PlannedDate": "2026-05-20", "ActualDate": "2026-05-22", "RawStatus": "Completed"},
    {"EventID": "EVT-90002", "FileID": "IMP-2026-999", "MilestoneName": "Container delivered", "PlannedDate": "2026-05-24", "ActualDate": "", "RawStatus": "Pending"},
    {"EventID": "EVT-90003", "FileID": "IMP-2026-998", "MilestoneName": "Customs entry lodged", "PlannedDate": "2026-06-02", "ActualDate": "2026-06-03", "RawStatus": "Completed"},
    {"EventID": "EVT-90004", "FileID": "IMP-2026-998", "MilestoneName": "Terminal release", "PlannedDate": "2026-06-06", "ActualDate": "", "RawStatus": "In Progress"},
])
# 2 rows with a milestone name that is not in dim_milestone
unknown = pd.DataFrame([
    {"EventID": "EVT-91001", "FileID": file_ids[3], "MilestoneName": "Bond cancellation", "PlannedDate": "2026-06-10", "ActualDate": "", "RawStatus": "Pending"},
    {"EventID": "EVT-91002", "FileID": file_ids[9], "MilestoneName": "Bond cancellation", "PlannedDate": "2026-06-15", "ActualDate": "", "RawStatus": "Pending"},
])
raw = pd.concat([raw, orphans, unknown], ignore_index=True)

# 6 exact duplicate rows (same EventID)
dups = raw.sample(6, random_state=SEED).copy()
raw = pd.concat([raw, dups], ignore_index=True)
raw = raw.sample(frac=1, random_state=SEED + 1).reset_index(drop=True)
raw.to_csv(DATA / "raw_milestone_events.csv", index=False)
print(f"files={N_FILES} raw_rows={len(raw)} events_before_dirt={evt_seq} disrupted_files={len(disrupted)}")
print("raw status:", raw["RawStatus"].value_counts().to_dict())
print("written to", DATA)
