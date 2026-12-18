import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

import joblib
import numpy as np
import pandas as pd

PROJECT_DIR = Path(r"D:\VS Codes\Bangladesh Flood Prediction")
PROCESSED_DIR = PROJECT_DIR / "Data" / "_processed"
MODEL_DIR = PROJECT_DIR / "models"

HORIZONS = ["24H", "48H", "72H"]
RAW = ["rainfall_local_mm", "rainfall_upstream_mm", "soil_moisture_local", "river_discharge_m3s"]
RAIN = ["rainfall_local_mm", "rainfall_upstream_mm"]
HISTORY_DAYS = 120
WARNING_LEVEL = 0.50
WATCH_LEVEL = 0.25

FIELDS = [
    ("rainfall_local_mm", "Rainfall at the station today (mm)", True, 0, 1000),
    ("rainfall_upstream_mm", "Rainfall upstream today (mm)", True, 0, 1000),
    ("soil_moisture_local", "Soil moisture today (0 to 1)", True, 0, 1),
    ("river_discharge_m3s", "River discharge today (m³/s, optional)", False, 0, 500000),
]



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

    for c in ["rainfall_local_mm", "rainfall_upstream_mm", "rainfall_local_mm_sum7d",
                "rainfall_upstream_mm_sum7d", "river_discharge_m3s"]: g[f"{c}_log"] = np.log1p(g[c])

    g["discharge_available"] = g["river_discharge_m3s"].notna().astype("int8")
    return g.reset_index().replace([np.inf, -np.inf], np.nan)


class Predictor:
    def __init__(self):
        self.models = {h: joblib.load(MODEL_DIR / f"model_{h}.joblib") for h in HORIZONS}
        self.features = pd.read_csv(PROCESSED_DIR / "feature_list.csv")["feature"].tolist()

        ratio_cols = [f"{c}_trend_ratio" for c in RAIN]
        columns = ["date", "station_id", "station_name", "elevation_m", "hand_m", "station_code"] + RAW + ratio_cols
        data = pd.read_parquet(PROCESSED_DIR / "Bangladesh_Flood_Features.parquet", columns=columns)
        data["station_id"] = data["station_id"].astype(str)
        data["station_name"] = data["station_name"].astype(str)

        self.data = data.sort_values(["station_id", "date"]).reset_index(drop=True)
        self.static = self.data.groupby("station_id")[["elevation_m", "hand_m", "station_code"]].first()
        self.caps = {c: float(self.data[c].max()) for c in ratio_cols}
        self.station_ids = self.data.drop_duplicates("station_id").set_index("station_name")["station_id"].to_dict()

    def station_names(self):
        return sorted(self.station_ids)

    def latest_record(self, station_name):
        sid = self.station_ids[station_name]
        return self.data[self.data["station_id"] == sid].iloc[-1]

    def build_row(self, station_name, date, readings):
        sid = self.station_ids[station_name]
        past = self.data[(self.data["station_id"] == sid) & (self.data["date"] < date)].tail(HISTORY_DAYS)
        today = pd.DataFrame([{"date": date, "station_id": sid, **readings}])
        history = pd.concat([past[["date", "station_id"] + RAW], today], ignore_index=True)

        station = self.static.loc[sid].to_dict()
        station["station_id"] = sid
        built = build_station(history, station, self.caps)

        row = built[built["date"] == date][self.features]
        gap_days = (date - past["date"].max()).days - 1 if len(past) else None
        return row, gap_days

    def predict(self, station_name, date, readings):
        row, gap_days = self.build_row(station_name, date, readings)
        scores = {h: float(self.models[h].predict_proba(row)[0, 1]) for h in HORIZONS}
        return scores, gap_days


def risk_level(score):
    if score >= WARNING_LEVEL:
        return "HIGH RISK", "#C0392B"
    if score >= WATCH_LEVEL:
        return "WATCH", "#D68910"
    return "LOW RISK", "#1E8449"


class FloodApp(tk.Tk):
    def __init__(self, predictor):
        super().__init__()
        self.predictor = predictor
        self.title("Bangladesh Flood Predictor (MIDMahin)")
        self.resizable(False, False)
        self.configure(padx=24, pady=20)

        ttk.Label(
            self, text="Bangladesh Flood Predictor", font=("Segoe UI", 18, "bold")
        ).grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(
            self,
            text=
            "The models need 65 features!!"
            "\nSuch as 7-day rainfall totals and soil moisture trends, not just four readings. "
            "\nSo the program takes the station's previous 120 days from My stored data, "
            "\nadds the readings you typed as today, "
            "\nRebuilds all 65 features, and passes them to the models.",
            font=("Segoe UI", 9), foreground="#555555", wraplength=460,
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 14))
        ttk.Label(
                    self,
                    text="Enter today's measurements to see the flood risk for next 24, 48 and 72 hours.",
                    font=("Segoe UI", 10),
                ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(0, 14))

        ttk.Label(self, text="Station").grid(row=3, column=0, sticky="w", pady=4)
        self.station = ttk.Combobox(self, values=predictor.station_names(), state="readonly", width=34)
        self.station.current(0)
        self.station.grid(row=3, column=1, pady=4)

        ttk.Label(self, text="Date (YYYY-MM-DD)").grid(row=4, column=0, sticky="w", pady=4)
        self.date_entry = ttk.Entry(self, width=37)
        self.date_entry.grid(row=4, column=1, pady=4)

        self.entries = {}
        for i, (key, label, required, low, high) in enumerate(FIELDS, start=5):
            ttk.Label(self, text=label).grid(row=i, column=0, sticky="w", pady=4, padx=(0, 16))
            entry = ttk.Entry(self, width=37)
            entry.grid(row=i, column=1, pady=4)
            self.entries[key] = entry

        buttons = ttk.Frame(self)
        buttons.grid(row=9, column=0, columnspan=2, pady=14)
        ttk.Button(buttons, text="Predict flood risk", command=self.on_predict).pack(side="left", padx=6)
        ttk.Button(buttons, text="Fill with latest record", command=self.fill_latest).pack(side="left", padx=6)

        self.result_labels = {}
        for i, horizon in enumerate(HORIZONS, start=10):
            ttk.Label(self, text=f"Next {horizon[:-1]} hours", font=("Segoe UI", 11)).grid(row=i, column=0, sticky="w", pady=3)
            label = tk.Label(self, text="-", font=("Segoe UI", 13, "bold"), anchor="w")
            label.grid(row=i, column=1, sticky="w", pady=3)
            self.result_labels[horizon] = label

        self.note = ttk.Label(self, text="", font=("Segoe UI", 9), foreground="#555555", wraplength=460)
        self.note.grid(row=13, column=0, columnspan=2, sticky="w", pady=(12, 0))

        self.station.bind("<<ComboboxSelected>>", lambda event: self.fill_latest())
        self.fill_latest()

    def fill_latest(self):
        record = self.predictor.latest_record(self.station.get())
        self.date_entry.delete(0, "end")
        self.date_entry.insert(0, f"{record['date']:%Y-%m-%d}")
        for key, entry in self.entries.items():
            entry.delete(0, "end")
            if pd.notna(record[key]):
                entry.insert(0, f"{record[key]:.2f}")
        self.note.config(text="Fields filled with the latest record for this station. Change any value and press Predict.")

    def read_readings(self):
        readings = {}
        for key, label, required, low, high in FIELDS:
            text = self.entries[key].get().strip()
            if text == "":
                if required:
                    raise ValueError(f"{label} is required.")
                readings[key] = np.nan
                continue
            value = float(text)
            if not low <= value <= high:
                raise ValueError(f"{label} must be between {low} and {high}.")
            readings[key] = value
        return readings

    def read_date(self):
        try:
            return pd.Timestamp(self.date_entry.get().strip())
        except ValueError:
            raise ValueError("Date must look like 2026-08-07.")

    def on_predict(self):
        try:
            date = self.read_date()
            readings = self.read_readings()
            scores, gap_days = self.predictor.predict(self.station.get(), date, readings)
        except ValueError as error:
            messagebox.showerror("Check your input", str(error))
            return

        for horizon, score in scores.items():
            level, color = risk_level(score)
            self.result_labels[horizon].config(text=f"{score:.0%}   {level}", fg=color)

        if gap_days is None:
            message = "No earlier records exist for this station before this date."
        elif gap_days > 0:
            message = f"Warning: stored history ends {gap_days} day(s) before this date, so results may be unreliable."
        else:
            message = "Scores are risk indicators, not exact probabilities. About 5% of days have a real flood."
        self.note.config(text=message)


if __name__ == "__main__":
    print("Loading models and data, please wait...😴")
    app = FloodApp(Predictor())
    app.mainloop()