"""Generate the synthetic cold-chain excursion dataset (all data is fake).

Writes CSVs to powerbi-projects/cold-chain-excursion-monitoring/data/.
Run from the repository root:  python powerbi-projects/scripts/gen_cold_chain.py
"""
from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

SEED = 42
HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent / "cold-chain-excursion-monitoring"
DATA = PROJECT / "data"
DATA.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(SEED)

# ---------------------------------------------------------------- dimensions
dates = pd.date_range("2026-01-01", "2026-03-31", freq="D")
dim_date = pd.DataFrame({
    "DateKey": dates.strftime("%Y-%m-%d"),
    "Date": dates.strftime("%Y-%m-%d"),
    "Year": dates.year,
    "Quarter": "Q" + dates.quarter.astype(str),
    "Month": dates.month,
    "MonthName": dates.strftime("%b"),
    "WeekOfYear": dates.isocalendar().week.astype(int),
    "WeekLabel": "W" + dates.isocalendar().week.astype(str).str.zfill(2),
})
dim_date.to_csv(DATA / "dim_date.csv", index=False)

lanes = pd.DataFrame([
    {"LaneName": "Lagos-Port Harcourt", "Origin": "Lagos", "Destination": "Port Harcourt", "DistanceKm": 620},
    {"LaneName": "Lagos-Abuja", "Origin": "Lagos", "Destination": "Abuja", "DistanceKm": 760},
    {"LaneName": "Port Harcourt-Enugu", "Origin": "Port Harcourt", "Destination": "Enugu", "DistanceKm": 200},
    {"LaneName": "Abuja-Kano", "Origin": "Abuja", "Destination": "Kano", "DistanceKm": 400},
])

sensor_ids = [f"S-0{i}" for i in range(1, 9)]
dim_sensor = pd.DataFrame({
    "SensorID": sensor_ids,
    "SensorModel": ["LogPro X1", "LogPro X1", "LogPro X2", "LogPro X2", "LogMini 4", "LogMini 4", "LogPro X2", "LogPro X1"],
    "CalibrationDueDate": ["2026-06-30", "2026-05-15", "2026-02-01", "2026-07-20", "2026-04-10", "2026-08-31", "2026-03-15", "2026-06-01"],
    "IsActive": ["Yes"] * 8,
})
dim_sensor.to_csv(DATA / "dim_sensor.csv", index=False)

products = pd.DataFrame([
    {"ProductClass": "Chilled seafood", "LowerBoundC": 2.0, "UpperBoundC": 8.0, "SetpointC": 5.0},
    {"ProductClass": "Frozen seafood", "LowerBoundC": -20.0, "UpperBoundC": -16.0, "SetpointC": -18.0},
])
products.to_csv(DATA / "product_profile.csv", index=False)

# 32 shipments across 11 weeks (Mon/Wed/Fri departures; last week trimmed to two)
start_dates = []
for w in range(11):
    base = pd.Timestamp("2026-01-05") + pd.Timedelta(days=7 * w)
    start_dates += [base, base + pd.Timedelta(days=2), base + pd.Timedelta(days=4)]
start_dates = start_dates[:32]
lane_idx = np.array([0, 1, 2, 3] * 8)
# Make Port Harcourt-Enugu mostly sensor S-03 (a sensor with an overdue calibration date).
sensor_choice = []
for i, li in enumerate(lane_idx):
    if li == 2:
        # the Port Harcourt-Enugu lane mostly uses sensor S-03 (overdue calibration), with a few others
        sensor_choice.append("S-03" if rng.random() < 0.8 else sensor_ids[(i * 3 + 5) % 8])
    else:
        sensor_choice.append(sensor_ids[(i * 3 + 1) % 8])
product_choice = ["Chilled seafood" if i % 3 != 0 else "Frozen seafood" for i in range(32)]

shipments = []
readings = []
reading_counter = 0
row_counter = 0
for i in range(32):
    ship_id = f"SHP-{i+1:03d}"
    lane = lanes.iloc[lane_idx[i]]
    sensor_id = sensor_choice[i]
    prod = product_choice[i]
    prow = products.loc[products["ProductClass"] == prod].iloc[0]
    start = start_dates[i]
    duration_days = 10
    shipments.append({
        "ShipmentID": ship_id, "LaneName": lane["LaneName"], "Origin": lane["Origin"],
        "Destination": lane["Destination"], "ProductClass": prod,
        "SetpointBand": f"{prow['LowerBoundC']:.0f} to {prow['UpperBoundC']:.0f} C",
        "LowerBoundC": prow["LowerBoundC"], "UpperBoundC": prow["UpperBoundC"],
        "SensorID": sensor_id, "ShipDate": start.strftime("%Y-%m-%d"),
        "DurationDays": duration_days, "ExpectedReadings": duration_days * 6,
    })
    # 4-hourly readings for 10 days = 60 slots
    for k in range(duration_days * 6):
        ts = start + pd.Timedelta(hours=4 * k + 2)
        week = ts.isocalendar().week
        heat_mult = 1.8 if week == 10 else (1.25 if week == 11 else 1.0)
        lane_mult = 2.4 if lane["LaneName"] == "Port Harcourt-Enugu" else 1.0
        sensor_mult = 2.0 if sensor_id == "S-03" else 1.0
        base = prow["SetpointC"]
        diurnal = 0.9 * np.sin(2 * np.pi * (ts.hour / 24.0))
        temp = base + diurnal + rng.normal(0, 0.35)
        p_exc = min(0.02 * lane_mult * sensor_mult * heat_mult, 0.40)
        raw_quality = "OK"
        if rng.random() < p_exc:
            temp = prow["UpperBoundC"] + 1.0 + abs(rng.normal(0, 2.2))
        if prod == "Frozen seafood":
            temp = round(temp, 2)
        else:
            temp = round(temp, 2)
        row_counter += 1
        # dirt: missing temperature ~1.3%, sensor fault ~0.6%
        u = rng.random()
        if u < 0.013:
            raw_quality = "MISSING_TEMP"
            temp_str = "N/A"
        elif u < 0.019:
            raw_quality = "SENSOR_FAULT"
            temp_str = f"{temp:.2f}"
        else:
            temp_str = f"{temp:.2f}"
        sid = sensor_id
        if rng.random() < 0.004:
            sid = " " + sensor_id.lower() + " "
        readings.append({
            "ReadingID": f"RD-{row_counter:06d}", "ShipmentID": ship_id, "SensorID": sid,
            "ReadingTimestamp": ts.strftime("%Y-%m-%d %H:%M"), "TempC": temp_str,
            "RawQuality": raw_quality,
        })

dim_shipment = pd.DataFrame(shipments)
fact = pd.DataFrame(readings)

# Inject extra dirt in the raw fact log:
# 1) five exact duplicate rows (same ReadingID)
dups = fact.sample(5, random_state=SEED).copy()
fact = pd.concat([fact, dups], ignore_index=True)
# 2) three rows referencing unknown shipments (should be dropped on inner join)
orphans = pd.DataFrame([
    {"ReadingID": "RD-900001", "ShipmentID": "SHP-999", "SensorID": "S-01", "ReadingTimestamp": "2026-02-10 08:00", "TempC": "5.20", "RawQuality": "OK"},
    {"ReadingID": "RD-900002", "ShipmentID": "SHP-999", "SensorID": "S-02", "ReadingTimestamp": "2026-02-10 12:00", "TempC": "6.10", "RawQuality": "OK"},
    {"ReadingID": "RD-900003", "ShipmentID": "SHP-999", "SensorID": "S-04", "ReadingTimestamp": "2026-02-11 08:00", "TempC": "4.90", "RawQuality": "OK"},
])
fact = pd.concat([fact, orphans], ignore_index=True)
# shuffle so duplicates are not adjacent
fact = fact.sample(frac=1, random_state=SEED).reset_index(drop=True)

dim_shipment.to_csv(DATA / "dim_shipment.csv", index=False)
fact.to_csv(DATA / "fact_sensor_reading_raw.csv", index=False)
lanes.to_csv(DATA / "lane.csv", index=False)

print(f"shipments={len(dim_shipment)} raw_reading_rows={len(fact)} sensors={len(dim_sensor)} lanes={len(lanes)}")
print("raw quality counts:", fact["RawQuality"].value_counts().to_dict())
print("written to", DATA)
