"""Generate synthetic container deposit / refund reconciliation data (all data is fake).

Writes raw CSVs to powerbi-projects/container-deposit-refund-recovery/data/.
Run from the repository root:  python powerbi-projects/scripts/gen_container_refunds.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

SEED = 7
rng = np.random.default_rng(SEED)
HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "container-deposit-refund-recovery" / "data"
DATA.mkdir(parents=True, exist_ok=True)

SNAPSHOT = pd.Timestamp("2026-06-30")
N_CONTAINERS = 140
START = pd.Timestamp("2026-01-05")
END = pd.Timestamp("2026-05-29")

# ------------------------------------------------------------------ dimensions
dates = pd.date_range("2026-01-01", "2026-07-31", freq="D")
dim_date = pd.DataFrame({
    "DateKey": dates.strftime("%Y-%m-%d"),
    "Date": dates.strftime("%Y-%m-%d"),
    "Year": dates.year,
    "Quarter": "Q" + dates.quarter.astype(str),
    "Month": dates.month,
    "MonthName": dates.strftime("%b"),
    "WeekOfYear": dates.isocalendar().week.astype(int),
})
dim_date.to_csv(DATA / "dim_date.csv", index=False)

segments = ["Distributor", "Trader", "Manufacturer", "Freight forwarder"]
dim_customer = pd.DataFrame({
    "CustomerID": [f"CUST-{i:02d}" for i in range(1, 11)],
    "CustomerName": [f"Customer {chr(64 + i)}" for i in range(1, 11)],  # synthetic labels
    "Segment": rng.choice(segments, 10),
})
dim_customer.to_csv(DATA / "dim_customer.csv", index=False)

TYPES = ["20ft Dry", "40ft Dry", "40ft Reefer"]
TYPE_P = [0.45, 0.35, 0.20]
TYPE_DEPOSIT = {"20ft Dry": 1_500_000, "40ft Dry": 2_500_000, "40ft Reefer": 4_000_000}
CARRIERS = ["Carrier A", "Carrier B", "Carrier C", "Carrier D"]

container_ids = [f"CNT-{i:04d}" for i in range(1, N_CONTAINERS + 1)]
c_types = rng.choice(TYPES, N_CONTAINERS, p=TYPE_P)
c_carriers = rng.choice(CARRIERS, N_CONTAINERS)
c_customers = rng.choice(dim_customer["CustomerID"], N_CONTAINERS)
dim_container = pd.DataFrame({
    "ContainerID": container_ids,
    "ContainerType": c_types,
    "Carrier": c_carriers,
    "CustomerID": c_customers,
    "IsActive": "Yes",
})
dim_container.to_csv(DATA / "dim_container.csv", index=False)

# ------------------------------------------------------------------ deposit ledger
span_days = (END - START).days
dep_offsets = np.sort(rng.integers(0, span_days + 1, N_CONTAINERS))
dep_dates = START + pd.to_timedelta(dep_offsets, unit="D")
pay_offsets = rng.integers(0, 5, N_CONTAINERS)                      # normal bank credit lag 0-4 days
pay_dates = dep_dates + pd.to_timedelta(pay_offsets, unit="D")
deposit_amounts = np.array([TYPE_DEPOSIT[t] for t in c_types], dtype=int)
deposit_ids = [f"DEP-2026-{i:04d}" for i in range(1, N_CONTAINERS + 1)]

deposits = pd.DataFrame({
    "DepositID": deposit_ids,
    "ContainerID": container_ids,
    "DepositDate": dep_dates.strftime("%Y-%m-%d"),
    "DepositAmount": deposit_amounts,
    "PaymentReference": [f"PAY-26-{i:05d}" for i in range(1, N_CONTAINERS + 1)],
    "PaymentDate": pay_dates.strftime("%Y-%m-%d"),
})

# ------------------------------------------------------------------ refund register
refund_rows = []
refund_seq = 0
returned_flags = rng.random(N_CONTAINERS) < 0.84
refunded_flags = np.zeros(N_CONTAINERS, dtype=bool)
for i in range(N_CONTAINERS):
    if not returned_flags[i]:
        continue
    if rng.random() >= 0.86:
        continue
    ret = dep_dates[i] + pd.Timedelta(days=int(rng.integers(21, 66)))
    rdate = ret + pd.Timedelta(days=int(rng.integers(7, 36)))
    if rdate > SNAPSHOT:
        continue
    u = rng.random()
    if u < 0.88:
        amount = deposit_amounts[i]
    else:
        factor = float(rng.choice([0.60, 0.75, 0.85]))
        amount = int(round(deposit_amounts[i] * factor / 50000) * 50000)
    refund_seq += 1
    refunded_flags[i] = True
    refund_rows.append({
        "RefundID": f"REF-2026-{refund_seq:04d}",
        "DepositID": deposit_ids[i],
        "RefundDate": rdate.strftime("%Y-%m-%d"),
        "RefundAmount": amount,
        "PaymentReference": f"RPAY-26-{refund_seq:05d}",
        "RefundChannel": str(rng.choice(["Bank transfer", "Bank transfer", "Cheque"])),
    })

refunds = pd.DataFrame(refund_rows)


def _blank_payment_refs(frame: pd.DataFrame, n: int) -> None:
    idx = rng.choice(frame.index.to_numpy(), min(n, len(frame)), replace=False)
    frame.loc[idx, "PaymentReference"] = ""


# 9 refunds received without a payment reference on the register
_blank_payment_refs(refunds, 9)

# 7 deposits recorded without a payment (value) date
blank_dep_idx = rng.choice(deposits.index.to_numpy(), 7, replace=False)
deposits.loc[blank_dep_idx, "PaymentDate"] = ""

# 3 deposit rows with untidy container keys (leading space / lower case)
dirty_dep_idx = rng.choice(np.setdiff1d(deposits.index.to_numpy(), blank_dep_idx), 3, replace=False)
for k in dirty_dep_idx:
    deposits.loc[k, "ContainerID"] = " " + deposits.loc[k, "ContainerID"].lower() + " "

# 4 orphan refunds whose DepositID does not exist in the deposit ledger
orphans = pd.DataFrame([
    {"RefundID": "REF-2026-9001", "DepositID": "DEP-2026-9999", "RefundDate": "2026-05-12", "RefundAmount": 1_200_000, "PaymentReference": "RPAY-26-90001", "RefundChannel": "Bank transfer"},
    {"RefundID": "REF-2026-9002", "DepositID": "DEP-2026-9998", "RefundDate": "2026-05-28", "RefundAmount": 900_000, "PaymentReference": "RPAY-26-90002", "RefundChannel": "Bank transfer"},
    {"RefundID": "REF-2026-9003", "DepositID": "DEP-2026-9999", "RefundDate": "2026-06-04", "RefundAmount": 1_750_000, "PaymentReference": "", "RefundChannel": "Cheque"},
    {"RefundID": "REF-2026-9004", "DepositID": "DEP-2026-9997", "RefundDate": "2026-06-18", "RefundAmount": 2_200_000, "PaymentReference": "RPAY-26-90004", "RefundChannel": "Bank transfer"},
])
refunds = pd.concat([refunds, orphans], ignore_index=True)

# 3 over-refunds: an extra payment against deposits that were already fully refunded
full = refunds[(refunds["RefundAmount"] > 0)].merge(
    deposits[["DepositID", "DepositAmount"]], on="DepositID", how="inner"
)
full = full[full["RefundAmount"] == full["DepositAmount"]]
over_pick = full.sample(3, random_state=SEED)
for j, (_, row) in enumerate(over_pick.iterrows(), start=1):
    rdate = pd.Timestamp(row["RefundDate"]) + pd.Timedelta(days=25 + 7 * j)
    if rdate > SNAPSHOT:
        rdate = pd.Timestamp(row["RefundDate"]) + pd.Timedelta(days=6)
    refunds.loc[len(refunds)] = {
        "RefundID": f"REF-2026-910{j}",
        "DepositID": row["DepositID"],
        "RefundDate": rdate.strftime("%Y-%m-%d"),
        "RefundAmount": int([300_000, 450_000, 200_000][j - 1]),
        "PaymentReference": f"RPAY-26-9100{j}",
        "RefundChannel": "Bank transfer",
    }

# 2 refund rows with impossible dates and 1 dated after the snapshot
refunds.loc[len(refunds)] = {"RefundID": "REF-2026-9201", "DepositID": deposit_ids[5], "RefundDate": "2026-13-05", "RefundAmount": 600_000, "PaymentReference": "RPAY-26-92001", "RefundChannel": "Bank transfer"}
refunds.loc[len(refunds)] = {"RefundID": "REF-2026-9202", "DepositID": deposit_ids[12], "RefundDate": "2026-02-30", "RefundAmount": 700_000, "PaymentReference": "RPAY-26-92002", "RefundChannel": "Bank transfer"}
refunds.loc[len(refunds)] = {"RefundID": "REF-2026-9203", "DepositID": deposit_ids[20], "RefundDate": "2027-01-12", "RefundAmount": 1_500_000, "PaymentReference": "RPAY-26-92003", "RefundChannel": "Bank transfer"}

# 6 exact duplicate refund rows (same RefundID)
dups = refunds.sample(6, random_state=SEED).copy()
refunds = pd.concat([refunds, dups], ignore_index=True)
# shuffle so duplicates are not adjacent
refunds = refunds.sample(frac=1, random_state=SEED + 1).reset_index(drop=True)

refunds.to_csv(DATA / "raw_refund_register.csv", index=False)
deposits.to_csv(DATA / "raw_deposit_ledger.csv", index=False)

print(f"containers={N_CONTAINERS} deposits={len(deposits)} raw_refund_rows={len(refunds)}")
print("refunded containers:", int(refunded_flags.sum()), "returned:", int(returned_flags.sum()))
print("raw register channels:", refunds["RefundChannel"].value_counts().to_dict())
print("written to", DATA)
