"""Rebuild web/assets/stats.json (chart numbers) from the stored data and models.

Every flood rate here uses rows whose label regime is "observed". The CSVs in
reports/ mix in flood-only rows, which makes the rates look far too high.

    ../.venv/bin/python backend/build_assets.py
"""

import json
from pathlib import Path

import joblib
import pandas as pd

LIVE = Path(__file__).resolve().parents[1]
REPO = LIVE.parent
REGIME = "flood_within_24h_label_regime"
RAIN_BINS = [-1, 10, 50, 100, 200, 5000]
SOIL_BINS = [0, 0.2, 0.3, 0.4, 1]
MIN_DAYS = 100

df = pd.read_parquet(
    REPO / "data" / "_processed" / "Bangladesh_Flood_Features.parquet",
    columns=[
        "date", "station_id", "rainfall_local_mm", "rainfall_local_mm_sum7d",
        "soil_moisture_local", "flood_within_24h", REGIME,
    ],
)
seen = df[df[REGIME].astype(str) == "observed"].copy()
seen["flood"] = seen["flood_within_24h"].astype(float) * 100
seen["rain_band"] = pd.cut(seen["rainfall_local_mm_sum7d"], RAIN_BINS, labels=False)
seen["soil_band"] = pd.cut(seen["soil_moisture_local"], SOIL_BINS, labels=False)

grid = []
for soil in range(len(SOIL_BINS) - 1):
    row = []
    for rain in range(len(RAIN_BINS) - 1):
        cell = seen[(seen["soil_band"] == soil) & (seen["rain_band"] == rain)]["flood"]
        row.append(round(cell.mean(), 1) if len(cell) >= MIN_DAYS else None)
    grid.append(row)

features = pd.read_csv(REPO / "models" / "model_features.csv")["feature"]
importance = {}
for horizon in ("24H", "48H", "72H"):
    model = joblib.load(REPO / "models" / f"model_{horizon}.joblib")
    top = pd.Series(model.feature_importances_, index=features).nlargest(8)
    importance[horizon] = [[name, round(float(v) * 100, 1)] for name, v in top.items()]

stats = {
    "rows": len(df),
    "observed": len(seen),
    "rate": round(seen["flood"].mean(), 1),
    "month_flood": seen.groupby(seen["date"].dt.month)["flood"].mean().round(1).tolist(),
    "month_rain": [round(float(v), 1) for v in df.groupby(df["date"].dt.month)["rainfall_local_mm"].mean()],
    "stations": [
        [sid, round(v, 1)]
        for sid, v in seen.groupby(seen["station_id"].astype(str))["flood"].mean().sort_values(ascending=False).items()
    ],
    "grid": grid,
    "importance": importance,
}
out = LIVE / "web" / "assets" / "stats.json"
out.write_text(json.dumps(stats), encoding="utf-8")
print(json.dumps(stats, indent=1))
