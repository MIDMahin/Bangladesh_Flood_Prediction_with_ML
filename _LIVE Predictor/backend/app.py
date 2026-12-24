from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from predictor import DEFAULT_DATE, DEFAULT_STATION, RAW, Predictor

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
STATIONS = json.loads((Path(__file__).parent / "stations.json").read_text(encoding="utf-8"))
STATION_BY_ID = {s["station_id"]: s for s in STATIONS}

app = FastAPI(title="Bangladesh Flood Predictor")
predictor = Predictor()


class PredictRequest(BaseModel):
    station_id: str
    date: str
    rainfall_local_mm: float = Field(ge=0, le=1000)
    rainfall_upstream_mm: float = Field(ge=0, le=1000)
    soil_moisture_local: float = Field(ge=0, le=1)
    river_discharge_m3s: float | None = Field(default=None, ge=0, le=500000)


def parse_date(value: str) -> pd.Timestamp:
    try:
        return pd.Timestamp(value)
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Date must look like 2024-09-10.") from exc


@app.get("/api/meta")
def meta():
    return {
        "default_date": DEFAULT_DATE,
        "default_station": DEFAULT_STATION,
        "min_date": f"{predictor.min_date:%Y-%m-%d}",
        "max_date": f"{predictor.max_date:%Y-%m-%d}",
        "horizons": ["24H", "48H", "72H"],
        "watch_level": 0.25,
        "warning_level": 0.50,
        "disclaimer": "demo",
    }


@app.get("/api/stations")
def stations():
    return STATIONS


@app.get("/api/record")
def record(station_id: str, date: str):
    if station_id not in STATION_BY_ID:
        raise HTTPException(status_code=404, detail="Unknown station.")
    payload = predictor.record(station_id, parse_date(date))
    if payload is None:
        raise HTTPException(status_code=404, detail="No stored readings for this station.")
    return payload


@app.post("/api/predict")
def predict(body: PredictRequest):
    if body.station_id not in STATION_BY_ID:
        raise HTTPException(status_code=404, detail="Unknown station.")
    readings = {
        "rainfall_local_mm": body.rainfall_local_mm,
        "rainfall_upstream_mm": body.rainfall_upstream_mm,
        "soil_moisture_local": body.soil_moisture_local,
        "river_discharge_m3s": np.nan if body.river_discharge_m3s is None else body.river_discharge_m3s,
    }
    try:
        result = predictor.predict(body.station_id, parse_date(body.date), readings)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    result["station"] = STATION_BY_ID[body.station_id]
    result["readings"] = {k: readings[k] if k != "river_discharge_m3s" or not np.isnan(readings[k]) else None for k in RAW}
    return result


@app.get("/api/map-scores")
def map_scores(date: str):
    return {"date": date, **predictor.map_scores(parse_date(date))}


@app.get("/")
def home():
    return FileResponse(WEB / "index.html")


@app.get("/data")
def data_page():
    return FileResponse(WEB / "data.html")


@app.get("/models")
def models_page():
    return FileResponse(WEB / "models.html")


@app.get("/makers")
def makers_page():
    return FileResponse(WEB / "makers.html")


@app.get("/limits")
def limits_page():
    return FileResponse(WEB / "limits.html")


app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")
app.mount("/fonts", StaticFiles(directory=WEB / "fonts"), name="fonts")
app.mount("/css", StaticFiles(directory=WEB / "css"), name="css")
app.mount("/js", StaticFiles(directory=WEB / "js"), name="js")
