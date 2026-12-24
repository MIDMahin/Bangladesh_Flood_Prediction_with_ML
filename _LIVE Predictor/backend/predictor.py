from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
MODEL_DIR = REPO / "models"
DATA_DIR = REPO / "data" / "_processed"

HORIZONS = ["24H", "48H", "72H"]
RAW = [
    "rainfall_local_mm",
    "rainfall_upstream_mm",
    "soil_moisture_local",
    "river_discharge_m3s",
]
RAIN = ["rainfall_local_mm", "rainfall_upstream_mm"]
HISTORY_DAYS = 120
WARNING_LEVEL = 0.50
WATCH_LEVEL = 0.25
DEFAULT_DATE = "2024-09-10"
DEFAULT_STATION = "CO03"


def swi_filter(values, T=14):
    a = np.exp(-1 / T)
    out = np.full(len(values), np.nan)
    p = np.nan
    for i, v in enumerate(values):
        if np.isnan(p):
            p = v
        elif not np.isnan(v):
            p = a * p + (1 - a) * v
        out[i] = p
    return out


def build_station(g, static, caps):
    g = g.sort_values("date").set_index("date").asfreq("D")
    g["station_id"] = static["station_id"]
    g["elevation_m"] = static["elevation_m"]
    g["hand_m"] = static["hand_m"]
    g["station_code"] = static["station_code"]

    for c in RAW:
        for lag in (1, 2, 3, 5):
            g[f"{c}_lag{lag}d"] = g[c].shift(lag)
        g[f"{c}_missing"] = g[c].isna().astype("int8")

    for c in RAIN:
        s7 = g[c].rolling(7, min_periods=1).sum()
        s14 = g[c].rolling(14, min_periods=1).sum()
        g[f"{c}_sum7d"] = s7
        g[f"{c}_sum14d"] = s14
        ratio = (s7 / (s14 - s7)).replace([np.inf, -np.inf], np.nan)
        g[f"{c}_trend_ratio"] = ratio.clip(upper=caps[f"{c}_trend_ratio"])

    g["soil_moisture_delta_30d"] = g["soil_moisture_local"] - g["soil_moisture_local"].shift(30)
    g["soil_moisture_swi"] = swi_filter(g["soil_moisture_local"].to_numpy(dtype=float))

    g["month"] = g.index.month
    g["day_of_year"] = g.index.dayofyear
    g["month_sin"] = np.sin(2 * np.pi * g["month"] / 12)
    g["month_cos"] = np.cos(2 * np.pi * g["month"] / 12)
    g["is_monsoon"] = g["month"].between(6, 9).astype("int8")

    g["rain_local_sum3d"] = g["rainfall_local_mm"].rolling(3, min_periods=1).sum()
    g["rain_upstream_sum3d"] = g["rainfall_upstream_mm"].rolling(3, min_periods=1).sum()
    g["rain_local_sum30d"] = g["rainfall_local_mm"].rolling(30, min_periods=1).sum()
    g["rain_upstream_sum30d"] = g["rainfall_upstream_mm"].rolling(30, min_periods=1).sum()
    g["rain_local_max7d"] = g["rainfall_local_mm"].rolling(7, min_periods=1).max()
    g["rain_upstream_max7d"] = g["rainfall_upstream_mm"].rolling(7, min_periods=1).max()

    g["rain_local_change_1d"] = g["rainfall_local_mm"] - g["rainfall_local_mm_lag1d"]
    g["rain_upstream_change_1d"] = g["rainfall_upstream_mm"] - g["rainfall_upstream_mm_lag1d"]
    g["soil_change_1d"] = g["soil_moisture_local"] - g["soil_moisture_local_lag1d"]
    g["soil_change_3d"] = g["soil_moisture_local"] - g["soil_moisture_local_lag3d"]
    g["discharge_change_1d"] = g["river_discharge_m3s"] - g["river_discharge_m3s_lag1d"]
    g["discharge_change_3d"] = g["river_discharge_m3s"] - g["river_discharge_m3s_lag3d"]

    g["discharge_mean3d"] = g["river_discharge_m3s"].rolling(3, min_periods=1).mean()
    g["discharge_mean7d"] = g["river_discharge_m3s"].rolling(7, min_periods=1).mean()
    g["discharge_max7d"] = g["river_discharge_m3s"].rolling(7, min_periods=1).max()

    g["rain_x_soil"] = g["rainfall_local_mm_sum7d"] * g["soil_moisture_swi"]
    g["upstream_rain_x_soil"] = g["rainfall_upstream_mm_sum7d"] * g["soil_moisture_swi"]
    g["upstream_local_ratio"] = g["rainfall_upstream_mm_sum7d"] / (g["rainfall_local_mm_sum7d"] + 1)
    g["elevation_hand_ratio"] = g["elevation_m"] / (g["hand_m"] + 1)

    for c in [
        "rainfall_local_mm",
        "rainfall_upstream_mm",
        "rainfall_local_mm_sum7d",
        "rainfall_upstream_mm_sum7d",
        "river_discharge_m3s",
    ]:
        g[f"{c}_log"] = np.log1p(g[c])

    g["discharge_available"] = g["river_discharge_m3s"].notna().astype("int8")
    return g.reset_index().replace([np.inf, -np.inf], np.nan)


def risk_level(score: float) -> str:
    if score >= WARNING_LEVEL:
        return "HIGH"
    if score >= WATCH_LEVEL:
        return "WATCH"
    return "LOW"


class Predictor:
    def __init__(self):
        self.models = {h: joblib.load(MODEL_DIR / f"model_{h}.joblib") for h in HORIZONS}
        self.features = pd.read_csv(MODEL_DIR / "model_features.csv")["feature"].tolist()

        ratio_cols = [f"{c}_trend_ratio" for c in RAIN]
        history_cols = [
            "date",
            "station_id",
            "station_name",
            "elevation_m",
            "hand_m",
            "station_code",
        ] + RAW + ratio_cols
        history_path = DATA_DIR / "station_history.parquet"
        source = history_path if history_path.exists() else DATA_DIR / "Bangladesh_Flood_Features.parquet"
        data = pd.read_parquet(source, columns=history_cols)
        data["station_id"] = data["station_id"].astype(str)
        data["station_name"] = data["station_name"].astype(str)
        data["date"] = pd.to_datetime(data["date"])

        self.data = data.sort_values(["station_id", "date"]).reset_index(drop=True)
        self.static = self.data.groupby("station_id")[["elevation_m", "hand_m", "station_code"]].first()
        self.caps = {c: float(self.data[c].max()) for c in ratio_cols}
        self.min_date = self.data["date"].min()
        self.max_date = self.data["date"].max()

        feat = pd.read_parquet(
            DATA_DIR / "Bangladesh_Flood_Features.parquet",
            columns=["date", "station_id"] + self.features,
        )
        feat["station_id"] = feat["station_id"].astype(str)
        feat["date"] = pd.to_datetime(feat["date"])
        self.feature_rows = feat

    def record(self, station_id: str, date: pd.Timestamp) -> dict | None:
        rows = self.data[(self.data["station_id"] == station_id) & (self.data["date"] == date)]
        if rows.empty:
            earlier = self.data[(self.data["station_id"] == station_id) & (self.data["date"] <= date)]
            if earlier.empty:
                return None
            row = earlier.iloc[-1]
        else:
            row = rows.iloc[0]
        payload = {
            "station_id": station_id,
            "date": f"{row['date']:%Y-%m-%d}",
            "requested_date": f"{date:%Y-%m-%d}",
        }
        for key in RAW:
            value = row[key]
            payload[key] = None if pd.isna(value) else float(value)
        return payload

    def build_row(self, station_id: str, date: pd.Timestamp, readings: dict):
        past = self.data[(self.data["station_id"] == station_id) & (self.data["date"] < date)].tail(
            HISTORY_DAYS
        )
        today = pd.DataFrame([{"date": date, "station_id": station_id, **readings}])
        history = pd.concat([past[["date", "station_id"] + RAW], today], ignore_index=True)
        station = self.static.loc[station_id].to_dict()
        station["station_id"] = station_id
        built = build_station(history, station, self.caps)
        row = built[built["date"] == date][self.features]
        gap_days = (date - past["date"].max()).days - 1 if len(past) else None
        history_end = f"{past['date'].max():%Y-%m-%d}" if len(past) else None
        return row, gap_days, history_end

    def predict(self, station_id: str, date: pd.Timestamp, readings: dict):
        if station_id not in self.static.index:
            raise ValueError("Unknown station.")
        row, gap_days, history_end = self.build_row(station_id, date, readings)
        if row.empty:
            raise ValueError("Could not build features for this date.")
        scores = {}
        for horizon in HORIZONS:
            score = float(self.models[horizon].predict_proba(row)[0, 1])
            scores[horizon] = {
                "score": score,
                "percent": round(score * 100),
                "risk": risk_level(score),
            }
        warning = None
        if gap_days is None:
            warning = "no_history"
        elif gap_days > 0:
            warning = "stale_history"
        elif date > self.max_date:
            warning = "after_dataset"
        return {
            "station_id": station_id,
            "date": f"{date:%Y-%m-%d}",
            "scores": scores,
            "gap_days": gap_days,
            "history_end": history_end,
            "warning": warning,
        }

    def map_scores(self, date: pd.Timestamp) -> dict:
        """Score every station from stored readings, using the last stored day if needed."""
        dates = self.feature_rows["date"]
        used = dates[dates <= date].max()
        if pd.isna(used):
            return {"used_date": None, "stations": []}
        day = self.feature_rows[dates == used].reset_index(drop=True)
        columns = {h: self.models[h].predict_proba(day[self.features])[:, 1] for h in HORIZONS}
        stations = []
        for i, station_id in enumerate(day["station_id"]):
            item = {"station_id": station_id}
            for horizon in HORIZONS:
                score = float(columns[horizon][i])
                item[horizon] = {"score": score, "percent": round(score * 100), "risk": risk_level(score)}
            stations.append(item)
        return {"used_date": f"{used:%Y-%m-%d}", "stations": stations}
