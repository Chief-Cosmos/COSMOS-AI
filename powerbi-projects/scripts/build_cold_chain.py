"""Mirror the Power Query cleaning for the cold-chain project, compute KPIs (DAX mirror),
draw schema diagrams and a dashboard preview, and write outputs/kpis.json.

Run:  python powerbi-projects/scripts/build_cold_chain.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from viz_common import draw_schema, draw_dashboard, TEAL, AMBER, CORAL, BLUE, PROJECT_COLORS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent / "cold-chain-excursion-monitoring"
DATA, OUT, DIAG, DASH = PROJECT / "data", PROJECT / "outputs", PROJECT / "diagrams", PROJECT / "dashboard"
for p in (OUT, DIAG, DASH):
    p.mkdir(exist_ok=True)


def clean() -> tuple[pd.DataFrame, pd.DataFrame]:
    raw = pd.read_csv(DATA / "fact_sensor_reading_raw.csv", dtype=str, keep_default_na=False)
    shipments = pd.read_csv(DATA / "dim_shipment.csv")
    raw["ReadingID"] = raw["ReadingID"].str.strip()
    raw["ShipmentID"] = raw["ShipmentID"].str.strip().str.upper()
    raw["SensorID"] = raw["SensorID"].str.strip().str.upper()
    raw["ReadingTimestamp"] = pd.to_datetime(raw["ReadingTimestamp"], format="%Y-%m-%d %H:%M", errors="coerce")
    raw["TempC"] = pd.to_numeric(raw["TempC"].replace({"N/A": np.nan, "": np.nan}), errors="coerce")
    n_raw = len(raw)
    raw = raw.drop_duplicates(subset=["ReadingID"], keep="first")
    n_dedup = len(raw)
    merged = raw.merge(
        shipments[["ShipmentID", "SensorID", "LaneName", "ProductClass", "LowerBoundC", "UpperBoundC"]],
        on="ShipmentID", how="inner", suffixes=("", "_dim"),
    )
    n_clean = len(merged)
    # use shipment's recorded sensor in dim; keep log sensor as separate col
    merged["ReadingQualityFlag"] = np.select(
        [merged["RawQuality"].eq("SENSOR_FAULT"), merged["TempC"].isna()],
        ["SensorFault", "MissingTemp"], default="Valid",
    )
    merged["IsExcursion"] = (merged["ReadingQualityFlag"] == "Valid") & (
        (merged["TempC"] < merged["LowerBoundC"]) | (merged["TempC"] > merged["UpperBoundC"])
    )
    merged["DateKey"] = merged["ReadingTimestamp"].dt.strftime("%Y-%m-%d")
    merged["WeekLabel"] = "W" + merged["ReadingTimestamp"].dt.isocalendar().week.astype(str).str.zfill(2)
    stats = {"raw_rows": n_raw, "after_dedupe": n_dedup, "dropped_duplicates": n_raw - n_dedup,
             "dropped_unknown_shipment": n_dedup - n_clean, "clean_rows": n_clean}
    return merged, stats


def main() -> None:
    clean_df, stats = clean()
    clean_df.to_csv(OUT / "fact_sensor_reading_clean.csv", index=False)

    valid = clean_df[clean_df["ReadingQualityFlag"] == "Valid"]
    exc = valid[valid["IsExcursion"]]
    total = len(clean_df)
    valid_n = len(valid)
    exc_n = len(exc)
    ships = clean_df["ShipmentID"].nunique()
    exc_ships = exc["ShipmentID"].nunique()
    invalid_n = total - valid_n
    weekly = valid.assign(w=valid["WeekLabel"]).groupby("w")["IsExcursion"].mean().mul(100).round(1)
    lane = valid.groupby("LaneName")["IsExcursion"].mean().mul(100).round(1).sort_values()
    lane_ship = exc.groupby("LaneName")["ShipmentID"].nunique().reindex(lane.index).fillna(0).astype(int)
    sensor = valid.groupby("SensorID")["IsExcursion"].mean().mul(100).round(1).sort_values(ascending=False)
    ship_flag = exc.groupby("ShipmentID").size().rename("ExcursionReadings")
    top_ship = ship_flag.sort_values(ascending=False).head(5)

    kpis = {
        "raw_rows": stats["raw_rows"],
        "clean_rows": total,
        "dropped_duplicates": stats["dropped_duplicates"],
        "dropped_unknown_shipment": stats["dropped_unknown_shipment"],
        "valid_readings": valid_n,
        "invalid_readings": invalid_n,
        "invalid_reading_rate_pct": round(100 * invalid_n / total, 2),
        "excursion_readings": exc_n,
        "excursion_rate_pct": round(100 * exc_n / valid_n, 2),
        "shipments_monitored": int(ships),
        "shipments_with_excursion": int(exc_ships),
        "shipments_with_excursion_pct": round(100 * exc_ships / ships, 1),
        "excursion_free_rate_pct": round(100 * (1 - exc_ships / ships), 1),
        "top_lane": lane.idxmax(),
        "top_lane_excursion_rate_pct": float(lane.max()),
        "lowest_lane": lane.idxmin(),
        "lowest_lane_excursion_rate_pct": float(lane.min()),
        "top_sensor": sensor.idxmax(),
        "top_sensor_excursion_rate_pct": float(sensor.max()),
        "weekly_excursion_rate_pct": weekly.to_dict(),
        "lane_excursion_rate_pct": lane.to_dict(),
        "sensor_excursion_rate_pct": sensor.to_dict(),
        "top_shipments_by_excursion_readings": top_ship.to_dict(),
    }
    # monthly totals for interpretation
    exc_by_prod = valid.groupby("ProductClass")["IsExcursion"].mean().mul(100).round(2).to_dict()
    kpis["product_excursion_rate_pct"] = exc_by_prod
    (OUT / "kpis.json").write_text(json.dumps(kpis, indent=2), encoding="utf-8")

    # ---- schema diagrams
    draw_schema(
        tables=[
            {"name": "DimDate", "x": 3, "y": 95, "w": 24, "color": BLUE,
             "cols": ["*DateKey (PK)", "Date", "Year", "Quarter", "Month", "WeekOfYear"]},
            {"name": "DimSensor", "x": 3, "y": 46, "w": 24, "color": PROJECT_COLORS[4],
             "cols": ["*SensorID (PK)", "SensorModel", "CalibrationDueDate", "IsActive"]},
            {"name": "Fact_SensorReading", "x": 37, "y": 93, "w": 28, "color": AMBER,
             "cols": ["*ReadingID (PK)", "ShipmentID (FK)", "SensorID (FK)", "DateKey (FK)",
                      "ReadingTimestamp", "TempC", "ReadingQualityFlag", "IsExcursion"]},
            {"name": "DimShipment", "x": 72, "y": 95, "w": 25, "color": TEAL,
             "cols": ["*ShipmentID (PK)", "LaneName", "Origin / Destination", "ProductClass",
                      "LowerBoundC / UpperBoundC", "SensorID", "ShipDate", "ExpectedReadings"]},
        ],
        relationships=[
            ("DimDate", "Fact_SensorReading", "1 to many", "right", "left"),
            ("DimSensor", "Fact_SensorReading", "1 to many", "right", "left"),
            ("DimShipment", "Fact_SensorReading", "1 to many", "left", "right"),
        ],
        title="Star schema — cold-chain excursion monitoring",
        subtitle="One fact table, three dimension tables; single-direction filtering from dimensions to fact.",
        note="All entity names and data are synthetic. DimShipment is denormalised (lane and product attributes) for reporting.",
        out_path=DIAG / "star_schema.png",
    )
    draw_schema(
        tables=[
            {"name": "lane", "x": 3, "y": 95, "w": 21, "color": BLUE,
             "cols": ["*lane_id (PK)", "lane_name", "origin", "destination", "distance_km"]},
            {"name": "shipment", "x": 27.3, "y": 95, "w": 21, "color": TEAL,
             "cols": ["*shipment_id (PK)", "lane_id (FK)", "product_id (FK)", "ship_date", "duration_days"]},
            {"name": "logger_assignment", "x": 51.6, "y": 95, "w": 21, "color": TEAL,
             "cols": ["*assignment_id (PK)", "shipment_id (FK)", "sensor_id (FK)", "assigned_from"]},
            {"name": "sensor", "x": 75.9, "y": 95, "w": 21, "color": PROJECT_COLORS[4],
             "cols": ["*sensor_id (PK)", "sensor_model", "calibration_due_date", "is_active"]},
            {"name": "product", "x": 3, "y": 45, "w": 21, "color": BLUE,
             "cols": ["*product_id (PK)", "product_class", "lower_bound_c", "upper_bound_c"]},
            {"name": "temperature_reading", "x": 51.6, "y": 45, "w": 23, "color": AMBER,
             "cols": ["*reading_id (PK)", "assignment_id (FK)", "reading_ts", "temp_c", "raw_quality"]},
        ],
        relationships=[
            ("lane", "shipment", "1 -> *", "right", "left"),
            ("product", "shipment", "1 -> *", "top", "bottom"),
            ("shipment", "logger_assignment", "1 -> *", "right", "left"),
            ("sensor", "logger_assignment", "1 -> *", "left", "right"),
            ("logger_assignment", "temperature_reading", "1 -> *", "bottom", "top"),
        ],
        title="Operational normal schema (3NF) — source system",
        subtitle="Lookup tables, a logger-assignment bridge, and a raw reading log; no derived excursion flags stored here.",
        note="The reporting star schema in Diagram 1 is built from this normalised source via Power Query.",
        out_path=DIAG / "normal_schema.png",
    )

    # ---- dashboard preview
    draw_dashboard(
        title="Cold-chain excursion monitoring — synthetic demo",
        subtitle="4-hourly logger readings · chilled 2-8 C and frozen -20 to -16 C bands · snapshot 31 Mar 2026",
        kpis=[
            ("Excursion rate", f"{kpis['excursion_rate_pct']:.1f}%", f"{exc_n:,} of {valid_n:,} valid readings", TEAL),
            ("Shipments with excursion", f"{exc_ships}/{ships}", f"{kpis['shipments_with_excursion_pct']:.1f}% of shipments", AMBER),
            ("Valid readings", f"{valid_n:,}", f"{total:,} clean rows after dedupe", BLUE),
            ("Invalid / missing", f"{invalid_n}", f"{kpis['invalid_reading_rate_pct']:.1f}% of clean rows", CORAL),
        ],
        panels=[
            {"type": "line", "title": "Weekly excursion rate (% of valid readings)",
             "labels": list(weekly.index), "values": list(weekly.values), "color": TEAL, "ylabel": "%"},
            {"type": "barh", "title": "Excursion rate by lane (%)",
             "labels": list(lane.index), "values": list(lane.values), "color": AMBER,
             "colors": [CORAL if v == lane.max() else TEAL for v in lane.values]},
        ],
        footer=f"Synthetic data only (seed 42). Top sensor: {sensor.idxmax()} ({sensor.max():.1f}% of its valid readings). Full figures in outputs/kpis.json.",
        out_path=DASH / "dashboard_preview.png",
    )
    print(json.dumps({k: v for k, v in kpis.items() if not isinstance(v, dict)}, indent=2))
    print("weekly:", weekly.to_dict())
    print("lane:", lane.to_dict())
    print("sensor:", sensor.to_dict())
    print("product:", exc_by_prod)
    print("top shipments:", top_ship.to_dict())


if __name__ == "__main__":
    main()
