"""Mirror the Power Query cleaning for the container deposit/refund project, compute KPIs
(DAX mirror), draw schema diagrams and a dashboard preview, and write outputs.

Run:  python powerbi-projects/scripts/build_container_refunds.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from viz_common import AMBER, BLUE, CORAL, PROJECT_COLORS, TEAL, draw_dashboard, draw_schema

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent / "container-deposit-refund-recovery"
DATA, OUT, DIAG, DASH = PROJECT / "data", PROJECT / "outputs", PROJECT / "diagrams", PROJECT / "dashboard"
for p in (OUT, DIAG, DASH):
    p.mkdir(exist_ok=True)

SNAPSHOT = pd.Timestamp("2026-06-30")


def clean() -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    deposits_raw = pd.read_csv(DATA / "raw_deposit_ledger.csv", dtype=str, keep_default_na=False)
    refunds_raw = pd.read_csv(DATA / "raw_refund_register.csv", dtype=str, keep_default_na=False)
    stats: dict[str, int] = {}

    # ---------------- deposits
    d = deposits_raw.copy()
    for c in ["DepositID", "ContainerID", "PaymentReference"]:
        d[c] = d[c].str.strip().str.upper()
    d["DepositDate"] = pd.to_datetime(d["DepositDate"], format="%Y-%m-%d", errors="coerce")
    d["PaymentDate"] = pd.to_datetime(d["PaymentDate"], format="%Y-%m-%d", errors="coerce")
    d["DepositAmount"] = pd.to_numeric(d["DepositAmount"], errors="coerce")
    stats["deposit_raw_rows"] = len(d)
    stats["deposit_rows_bad_date"] = int(d["DepositDate"].isna().sum())
    stats["deposit_rows_duplicate_id"] = int(d.duplicated(subset=["DepositID"]).sum())
    d = d[d["DepositDate"].notna()].drop_duplicates(subset=["DepositID"]).copy()
    stats["deposit_clean_rows"] = len(d)
    stats["deposit_container_ids_normalised"] = int(
        (deposits_raw["ContainerID"].str.strip().str.upper() != deposits_raw["ContainerID"]).sum()
    )
    d["HasPaymentDate"] = d["PaymentDate"].notna().astype(int)
    d["DepositDateKey"] = d["DepositDate"].dt.strftime("%Y-%m-%d")

    # ---------------- refunds
    r = refunds_raw.copy()
    for c in ["RefundID", "DepositID", "PaymentReference", "RefundChannel"]:
        r[c] = r[c].str.strip()
    for c in ["RefundID", "DepositID", "PaymentReference"]:
        r[c] = r[c].str.upper()
    r["RefundDate"] = pd.to_datetime(r["RefundDate"], format="%Y-%m-%d", errors="coerce")
    r["RefundAmount"] = pd.to_numeric(r["RefundAmount"], errors="coerce")
    stats["refund_raw_rows"] = len(r)
    stats["refund_rows_invalid_date"] = int(r["RefundDate"].isna().sum())
    r = r[r["RefundDate"].notna()].copy()
    stats["refund_rows_after_snapshot"] = int((r["RefundDate"] > SNAPSHOT).sum())
    r = r[r["RefundDate"] <= SNAPSHOT].copy()
    dup = r.duplicated(subset=["RefundID"], keep="first")
    stats["refund_duplicate_rows_removed"] = int(dup.sum())
    r = r[~dup].copy()

    m = r.merge(
        d[["DepositID", "ContainerID", "DepositAmount", "DepositDate"]],
        on="DepositID", how="left", suffixes=("", "_dep"),
    )
    m["IsMatched"] = m["ContainerID"].notna().astype(int)
    m["ContainerID"] = m["ContainerID"].fillna("UNMATCHED")
    m["HasPaymentReference"] = (m["PaymentReference"].str.len() > 0).astype(int)
    m["RefundDateKey"] = m["RefundDate"].dt.strftime("%Y-%m-%d")
    stats["refund_clean_rows"] = len(m)
    stats["refund_unmatched_rows"] = int((m["IsMatched"] == 0).sum())
    stats["refund_unreferenced_matched_rows"] = int(((m["IsMatched"] == 1) & (m["HasPaymentReference"] == 0)).sum())
    return d, m, stats


def main() -> None:
    d, m, stats = clean()

    matched = m[m["IsMatched"] == 1]
    unmatched = m[m["IsMatched"] == 0]
    unreferenced_matched = matched[matched["HasPaymentReference"] == 0]

    dep_amount = d.set_index("DepositID")["DepositAmount"]
    refund_by_dep = matched.groupby("DepositID")["RefundAmount"].sum()
    over = (refund_by_dep.reindex(dep_amount.index) - dep_amount).clip(lower=0)  # NaN -> 0 handled below
    over = over.fillna(0)

    deposits_total = float(d["DepositAmount"].sum())
    refunds_total = float(m["RefundAmount"].sum())
    matched_total = float(matched["RefundAmount"].sum())
    unmatched_total = float(unmatched["RefundAmount"].sum())
    unreferenced_total = float(unreferenced_matched["RefundAmount"].sum())
    over_total = float(over.sum())
    control_variance = unmatched_total + unreferenced_total + over_total

    deposit_ids_refunded = set(matched["DepositID"])
    open_dep = d[~d["DepositID"].isin(deposit_ids_refunded)]
    aged_open = open_dep[open_dep["DepositDate"] <= SNAPSHOT - pd.Timedelta(days=60)]
    no_pay_date = d[d["HasPaymentDate"] == 0]

    dim_container = pd.read_csv(DATA / "dim_container.csv")
    carrier_map = dim_container.set_index("ContainerID")["Carrier"].to_dict()
    type_map = dim_container.set_index("ContainerID")["ContainerType"].to_dict()

    # monthly deposits vs matched refunds, in NGN millions
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun"]
    dep_month = d.groupby(d["DepositDate"].dt.strftime("%b"))["DepositAmount"].sum().reindex(months).fillna(0) / 1e6
    ref_month = matched.groupby(matched["RefundDate"].dt.strftime("%b"))["RefundAmount"].sum().reindex(months).fillna(0) / 1e6

    # recovery rate by carrier / container type
    dep_c = d.assign(Carrier=d["ContainerID"].map(carrier_map)).groupby("Carrier")["DepositAmount"].sum()
    ref_c = matched.assign(Carrier=matched["ContainerID"].map(carrier_map)).groupby("Carrier")["RefundAmount"].sum()
    carrier_rate = (ref_c.reindex(dep_c.index).fillna(0) / dep_c * 100).round(1)
    dep_t = d.assign(Type=d["ContainerID"].map(type_map)).groupby("Type")["DepositAmount"].sum()
    ref_t = matched.assign(Type=matched["ContainerID"].map(type_map)).groupby("Type")["RefundAmount"].sum()
    type_rate = (ref_t.reindex(dep_t.index).fillna(0) / dep_t * 100).round(1)

    kpis = {
        "stats": stats,
        "deposits_total_ngn": deposits_total,
        "deposit_rows": int(len(d)),
        "containers_on_register": int(d["ContainerID"].nunique()),
        "deposits_without_payment_date_count": int(len(no_pay_date)),
        "deposits_without_payment_date_amount_ngn": float(no_pay_date["DepositAmount"].sum()),
        "refunds_total_ngn": refunds_total,
        "refund_rows": int(len(m)),
        "matched_refunds_ngn": matched_total,
        "matched_refund_rows": int(len(matched)),
        "unmatched_refunds_ngn": unmatched_total,
        "unmatched_refund_rows": int(len(unmatched)),
        "unreferenced_matched_refunds_ngn": unreferenced_total,
        "unreferenced_matched_refund_rows": int(len(unreferenced_matched)),
        "over_refund_ngn": over_total,
        "over_refund_deposits": int((over > 0).sum()),
        "control_variance_ngn": control_variance,
        "control_variance_pct_of_refunds": round(100 * control_variance / refunds_total, 2),
        "refund_recovery_rate_pct": round(100 * matched_total / deposits_total, 2),
        "refund_recovery_rate_incl_unmatched_pct": round(100 * refunds_total / deposits_total, 2),
        "outstanding_net_ngn": deposits_total - matched_total,
        "outstanding_rate_pct": round(100 * (deposits_total - matched_total) / deposits_total, 2),
        "containers_with_matched_refund": int(matched["ContainerID"].nunique()),
        "container_refund_rate_pct": round(100 * matched["ContainerID"].nunique() / d["ContainerID"].nunique(), 1),
        "deposits_with_matched_refund": int(len(deposit_ids_refunded)),
        "payment_reference_coverage_pct": round(100 * (matched_total - unreferenced_total) / matched_total, 2),
        "open_deposits_count": int(len(open_dep)),
        "open_deposits_amount_ngn": float(open_dep["DepositAmount"].sum()),
        "aged_open_deposits_gt60d_count": int(len(aged_open)),
        "aged_open_deposits_gt60d_amount_ngn": float(aged_open["DepositAmount"].sum()),
        "monthly_deposits_m_ngn": {k: round(v, 2) for k, v in dep_month.items()},
        "monthly_matched_refunds_m_ngn": {k: round(v, 2) for k, v in ref_month.items()},
        "carrier_deposits_ngn": {k: float(v) for k, v in dep_c.items()},
        "carrier_recovery_rate_pct": {k: float(v) for k, v in carrier_rate.items()},
        "type_deposits_ngn": {k: float(v) for k, v in dep_t.items()},
        "type_recovery_rate_pct": {k: float(v) for k, v in type_rate.items()},
        "control_buckets": [
            {"bucket": "Unmatched refunds (no deposit record)", "rows": int(len(unmatched)), "amount_ngn": unmatched_total},
            {"bucket": "Matched refunds without payment reference", "rows": int(len(unreferenced_matched)), "amount_ngn": unreferenced_total},
            {"bucket": "Over-refunds above deposit amount", "rows": int((over > 0).sum()), "amount_ngn": over_total},
            {"bucket": "TOTAL CONTROL VARIANCE", "rows": None, "amount_ngn": control_variance},
        ],
    }
    (OUT / "kpis.json").write_text(json.dumps(kpis, indent=2), encoding="utf-8")
    pd.DataFrame(kpis["control_buckets"]).to_csv(OUT / "control_summary.csv", index=False)

    # cleaned outputs (as loaded into the Power BI model)
    d[["DepositID", "ContainerID", "DepositDateKey", "DepositDate", "PaymentDate", "PaymentReference", "DepositAmount", "HasPaymentDate"]].to_csv(
        OUT / "fact_deposits_clean.csv", index=False)
    m[["RefundID", "DepositID", "ContainerID", "RefundDateKey", "RefundDate", "RefundAmount", "PaymentReference", "RefundChannel", "HasPaymentReference", "IsMatched"]].to_csv(
        OUT / "fact_refunds_clean.csv", index=False)

    # ---- schema diagrams
    draw_schema(
        tables=[
            {"name": "DimDate", "x": 8, "y": 95, "w": 27, "color": BLUE,
             "cols": ["*DateKey (PK)", "Date", "Year", "Quarter", "Month", "MonthName"]},
            {"name": "DimContainer", "x": 65, "y": 95, "w": 27, "color": PROJECT_COLORS[4],
             "cols": ["*ContainerID (PK)", "ContainerType", "Carrier", "CustomerName", "Segment", "IsActive"]},
            {"name": "FactDeposits", "x": 4, "y": 47, "w": 43, "color": TEAL,
             "cols": ["*DepositID (PK)", "ContainerID (FK)", "DepositDateKey (FK)", "DepositAmount", "HasPaymentDate"]},
            {"name": "FactRefunds", "x": 53, "y": 47, "w": 43, "color": AMBER,
             "cols": ["*RefundID (PK)", "DepositID (FK)", "ContainerID (FK)", "RefundDateKey (FK)", "RefundAmount", "HasPaymentReference"]},
        ],
        relationships=[
            ("DimDate", "FactDeposits", "", "bottom", "top"),
            ("DimDate", "FactRefunds", "", "bottom", "top"),
            ("DimContainer", "FactRefunds", "", "bottom", "top"),
            ("DimContainer", "FactDeposits", "", "bottom", "top"),
        ],
        title="Galaxy schema — deposits and refunds (two facts, shared dimensions)",
        subtitle="Conformed DimDate and DimContainer filter both fact tables via single-direction, one-to-many relationships.",
        note="Synthetic data. FactRefunds also carries IsMatched and (from the deposit) DepositAmount; unmatched refunds use ContainerID = 'UNMATCHED'.",
        out_path=DIAG / "star_schema.png",
    )
    draw_schema(
        tables=[
            {"name": "customer", "x": 3, "y": 95, "w": 22, "color": BLUE,
             "cols": ["*customer_id (PK)", "customer_name", "segment"]},
            {"name": "carrier", "x": 75, "y": 95, "w": 22, "color": BLUE,
             "cols": ["*carrier_id (PK)", "carrier_name", "settlement_days"]},
            {"name": "container", "x": 29, "y": 95, "w": 24, "color": TEAL,
             "cols": ["*container_id (PK)", "container_type", "carrier_id (FK)", "customer_id (FK)", "is_active"]},
            {"name": "deposit_ledger", "x": 14, "y": 50, "w": 29, "color": TEAL,
             "cols": ["*deposit_id (PK)", "container_id (FK)", "deposit_date", "deposit_amount", "payment_reference", "payment_date"]},
            {"name": "refund_receipt", "x": 55, "y": 50, "w": 28, "color": AMBER,
             "cols": ["*refund_id (PK)", "deposit_id (FK)", "refund_date", "refund_amount", "payment_reference", "refund_channel"]},
        ],
        relationships=[
            ("customer", "container", "1 -> *", "right", "left"),
            ("carrier", "container", "1 -> *", "left", "right"),
            ("container", "deposit_ledger", "1 -> *", "bottom", "top"),
            ("deposit_ledger", "refund_receipt", "1 -> *", "right", "left"),
        ],
        title="Operational normal schema (3NF) — source system",
        subtitle="Customers, carriers and containers in lookup tables; one deposit per container; refunds keyed to deposits.",
        note="Refund receipts whose deposit_id is missing from deposit_ledger are data exceptions — kept for the control desk, not dropped.",
        out_path=DIAG / "normal_schema.png",
    )

    # ---- dashboard preview
    rates = {k: float(v) for k, v in carrier_rate.items()}
    worst = min(rates, key=rates.get)
    draw_dashboard(
        title="Container deposit & refund reconciliation — synthetic demo",
        subtitle="140 containers · deposits Jan–May 2026 · refunds received to 30 Jun 2026 · all figures synthetic (NGN)",
        kpis=[
            ("Refund recovery rate", f"{kpis['refund_recovery_rate_pct']:.1f}%",
             f"matched refunds ÷ deposits paid", TEAL),
            ("Refunds received", f"NGN {refunds_total/1e6:,.2f}m",
             f"{kpis['refund_rows']} refund rows", BLUE),
            ("Outstanding net", f"NGN {kpis['outstanding_net_ngn']/1e6:,.2f}m",
             f"deposits less matched refunds", AMBER),
            ("Control variance", f"NGN {control_variance/1e6:,.2f}m",
             f"{kpis['control_variance_pct_of_refunds']:.1f}% of refunds received", CORAL),
        ],
        panels=[
            {"type": "line", "title": "Monthly deposits paid vs matched refunds (NGN m)",
             "labels": months, "values": [round(v, 2) for v in dep_month.values],
             "values2": [round(v, 2) for v in ref_month.values],
             "label": "Deposits", "label2": "Matched refunds",
             "color": BLUE, "color2": TEAL, "ylabel": "NGN million", "value_fmt": "{:.2f}"},
            {"type": "barh", "title": "Recovery rate by carrier (% of deposits recovered)",
             "labels": list(rates.keys()), "values": list(rates.values()),
             "colors": [CORAL if k == worst else TEAL for k in rates],
             "value_fmt": "{:.1f}%"},
        ],
        footer=("Synthetic data only (seed 7). Control variance = unmatched refunds + unreferenced matched refunds + over-refunds. "
                f"Deposits without payment date: {kpis['deposits_without_payment_date_count']} (NGN {kpis['deposits_without_payment_date_amount_ngn']/1e6:,.2f}m)."),
        out_path=DASH / "dashboard_preview.png",
    )

    print(json.dumps({k: v for k, v in kpis.items() if not isinstance(v, (dict, list))}, indent=2))
    print("stats:", stats)
    print("recovery rate by carrier:", rates)
    print("recovery rate by type:", type_rate.to_dict())
    print("monthly deposits (m):", dep_month.round(2).to_dict())
    print("monthly matched refunds (m):", ref_month.round(2).to_dict())


if __name__ == "__main__":
    main()
