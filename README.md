# 🌊 Bangladesh Flood Prediction with ML

Machine learning models that predict whether a flood will occur at a river monitoring station within **24, 48, or 72 hours**, using rainfall, soil moisture, river discharge, and terrain data across 30 stations in Bangladesh (1950–2026).

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Jupyter](https://img.shields.io/badge/Jupyter-Notebook-F37626?logo=jupyter&logoColor=white)
![Power BI](https://img.shields.io/badge/Power%20BI-Dashboard-F2C811?logo=powerbi&logoColor=black)
![XGBoost](https://img.shields.io/badge/XGBoost-ML%20Model-EB5E28)
![Machine Learning](https://img.shields.io/badge/Machine%20Learning-Flood%20Prediction-informational)
![License](https://img.shields.io/badge/License-Open%20Use-green)

---

## 📌 Overview

This project walks through a full data science pipeline for flood early-warning: auditing and cleaning raw station data, exploratory and statistical analysis, feature engineering, training and comparing three models (Logistic Regression, Random Forest, XGBoost) at three warning horizons, a numerical Power BI dashboard, and two working flood-risk predictors (a desktop app and a local web page).

**Goal:** give an early flood warning signal for a station, 24 to 72 hours ahead.

## ⚡ Read this first:

### The models need 65 features!!
>
> Such as 7-day rainfall totals and soil moisture trends, not just four readings.
>
> So the program takes the station's previous 120 days from my stored data,
> adds the readings you typed as today,
> rebuilds all 65 features,
> and passes them to the models.
>
> **Why this matters:** a flood depends on what happened over the last weeks, not just today. The live predictors handle this feature engineering for you.

## 🔑 Key Findings

- The dataset has about 839,000 daily rows across 30 stations, but only ~91,000 rows carry **observed** flood labels (2012–2026). Older rows marked `unobserved_positive` are flood days only and are excluded from every flood rate to avoid inflating the numbers.
- River discharge data is ~61% missing overall and only exists from 1997 onward.
- **XGBoost was the best model at every horizon** on PR-AUC, precision, and F1. Logistic Regression had the highest recall but far more false alarms.
- Flood risk is concentrated in the monsoon (May–October), peaking in August–September.
- Heavy 7-day rainfall combined with already-saturated soil is the strongest flood signal.
- **The dataset is imbalanced** — only about 5% of observed days have a flood within 24 hours. Feeding the models more recent, better-balanced data (more flood days, more station-years) would likely improve precision and make the live predictor more reliable.

## 📊 Results (test set, observed labels only)

| Horizon | Best Model | ROC-AUC | PR-AUC | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| 24H | XGBoost | 0.904 | 0.364 | 0.196 | 0.745 | 0.310 |
| 48H | XGBoost | 0.892 | 0.357 | 0.213 | 0.810 | 0.337 |
| 72H | XGBoost | 0.876 | 0.360 | 0.230 | 0.824 | 0.359 |

> Precision is deliberately low: the models are tuned to **catch floods**, not to avoid false alarms. Full comparison tables are in [`reports/comparison_all_results.csv`](reports/comparison_all_results.csv).

---

## 🗂️ Project Structure

```
Bangladesh_Flood_Prediction_with_ML/
│
├── data/
│   ├── _raw/                        ← Bangladesh_Flood_info.parquet (see Dataset section)
│   └── _processed/                  ← cleaned + feature-engineered parquet files
│
├── notebooks/
│   ├── 01_Data_audit.ipynb
│   ├── 02_Data_Cleaning.ipynb
│   ├── 03_EDA.ipynb
│   ├── 04_Statistical_Analysis.ipynb
│   ├── 05_Feature_Engineering.ipynb
│   ├── 06_Flood_Prediction_24H.ipynb
│   ├── 07_Flood_Prediction_48H.ipynb
│   ├── 08_Flood_Prediction_72H.ipynb
│   ├── 09_Model_Comparison.ipynb
│   └── Live_Prediction.ipynb
│
├── models/
│   ├── model_24H.joblib
│   ├── model_48H.joblib
│   ├── model_72H.joblib
│   └── model_features.csv
│
├── reports/
│   ├── figures/                     ← all chart PNGs exported from the notebooks
│   └── *.csv                        ← audit, cleaning, EDA, stats and comparison tables
│
├── Presentations/
│   ├── Flood_Prediction_ML_Presentation.pptx
│   └── Numeric_powerbi_presentation.pbix
│
├── _LIVE Predictor/
│   ├── Python_GUI/
│   │   └── Predictor_GUI.py         ← desktop Tkinter predictor
│   ├── backend/                     ← FastAPI prediction server
│   ├── web/                         ← local HTML/CSS run-able webpage version
│   │   ├── index.html
│   │   └── css/style.css
│   └── run.bat                      ← starts the local web app
│
├── requirements.txt
└── README.md
```

Jump straight to: [notebooks](NoteBooks/) · [models](models/) · [reports](reports/) · [Power BI dashboard](Presentations/Numeric_powerbi_presentation.pbix) · [live predictor (desktop)](_LIVE%20Predictor/Python_GUI/Predictor_GUI.py) · [live predictor (web)](_LIVE%20Predictor/web)

---

## 📁 Dataset

The raw dataset (`data/_raw/Bangladesh_Flood_info.parquet`, ~45 MB) is included in this repository in **Parquet** format for faster loading. If you want to inspect it as a regular spreadsheet or CSV, convert it with a couple of lines of Python:

```python
import pandas as pd

df = pd.read_parquet("data/_raw/Bangladesh_Flood_info.parquet")
df.to_csv("data/_raw/Bangladesh_Flood_Info.csv", index=False)
```

This will produce a much larger CSV file (roughly 300+ MB uncompressed), so it isn't committed to the repo by default.

**Original source data:** gratefully adapted from [Shahriar Srabon's repository](https://github.com/Srabon-bot). Thank you, Srabon, for making the raw station data available. 🙏

---

## 🔄 Workflow

| Step | Notebook | What it does |
|---|---|---|
| 1 | [01_Data_audit.ipynb](NoteBooks/01_Data_audit.ipynb) | Structure, missing values, duplicates, outliers |
| 2 | [02_Data_Cleaning.ipynb](NoteBooks/02_Data_Cleaning.ipynb) | Fixes types, removes duplicates, handles missing values and extreme ratios |
| 3 | [03_EDA.ipynb](NoteBooks/03_EDA.ipynb) | Seasonality, station differences, flood vs non-flood patterns |
| 4 | [04_Statistical_Analysis.ipynb](NoteBooks/04_Statistical_Analysis.ipynb) | Significance tests, feature separation, time-lag checks |
| 5 | [05_Feature_Engineering.ipynb](NoteBooks/05_Feature_Engineering.ipynb) | Rolling windows, lags, daily deltas, interactions, calendar features |
| 6–8 | [06](NoteBooks/06_Flood_Prediction_24H.ipynb) / [07](NoteBooks/07_Flood_Prediction_48H.ipynb) / [08](NoteBooks/08_Flood_Prediction_72H.ipynb) | Trains Logistic Regression, Random Forest and XGBoost per horizon |
| 9 | [09_Model_Comparison.ipynb](NoteBooks/09_Model_Comparison.ipynb) | Compares all models and horizons |

## 🧠 Methodology Notes

- **Time-based split**, never random — the model is always tested on dates after its training window, so scores reflect real forecasting conditions.
- **Label-regime fix:** flood labels are only trusted where the dataset marks them `observed`. Older `unobserved_positive` rows (flood days only, no matched normal days) are excluded everywhere, including the Power BI dashboard, because they would otherwise fake a much higher flood rate.
- **Leakage removed:** `flood_byStor`, its missing-flag column, and sparse `upstream_*_discharge_lag*` columns were excluded from the feature set after being found to leak the answer or add almost no real signal.
- **Class imbalance** handled with `class_weight="balanced"` / `scale_pos_weight`, since floods are the rare class (~5% of observed days).

---

## 🖥️ Live Flood Predictor

Two working predictors are included so the project doesn't stop at notebooks.

### 1. Desktop app — `_LIVE Predictor/Python_GUI/Predictor_GUI.py`

A small Tkinter window where you pick a station and date, type in today's readings, and get a flood-risk score for the next 24, 48 and 72 hours — using the saved `.joblib` models directly, no server needed.

![Tkinter GUI](/reports/figures/GUI.png)


```bash
python "_LIVE Predictor/Python_GUI/Predictor_GUI.py"
```

> ### ⚡ Important: The models need 65 features!!
>
> Such as 7-day rainfall totals and soil moisture trends, not just four readings.
>
> So the program takes the station's previous 120 days from my stored data,
> adds the readings you typed as today,
> rebuilds all 65 features,
> and passes them to the models.
>
> **Why this matters:** a flood depends on what happened over the last weeks, not just today. Typing four numbers alone would tell the model almost nothing about soil saturation or rainfall build-up, so the app does the feature engineering for you.

### 2. Local web page — `_LIVE Predictor/web/`

A simple, locally run-able HTML + CSS front end for the same idea. Open `index.html` in your browser (or serve it locally) to use it as a lightweight, no-install alternative to the desktop app.

On Windows, double-click [`_LIVE Predictor/run.bat`](_LIVE%20Predictor/run.bat) to start the web app. It creates the Python environment and installs dependencies the first time, then serves the app at `http://127.0.0.1:8000/`.

> ⚠️ Both tools are demonstration-grade. Precision is low (see Results), so treat every score as "worth checking," not as a certainty.

| Predictor page | Bangla page | Limitation |
| :---: | :---: | :---: |
| ![Predictor page](/reports/figures/prediction_page.png) | ![Bangla page](/reports/figures/bangla_predictor_page.png) | ![Limitation](/reports/figures/limitations.png) |


---


## 📊 Power BI Dashboard

A fully numerical dashboard (no model/ML terminology) covering:

1. **Overview** — dataset scale, yearly rainfall trend, label coverage by year
2. **Seasonality & Drivers** — monthly flood rate, rainfall/discharge/soil-moisture patterns
3. **Station Analysis** — flood rate ranking by station, elevation vs. flood rate
4. **Flood Risk Thresholds** — flood rate by rainfall and soil-moisture bands
5. **Map** — district-level flood rate across Bangladesh

File: [`Presentations/Numeric_powerbi_presentation.pbix`](Presentations/Numeric_powerbi_presentation.pbix)


| Overview page | Map page |
| :---: | :---: |
| ![Overview page](reports/figures/dashboard_overview.png) | ![Map page](reports/figures/dashboard_map.png) |
| **Seasonality page** | **Station page** |
| ![Seasonality page](reports/figures/dashboard_seasonality.png) | ![Station Analysis page](reports/figures/dashboard_stations.png) |
| **Thresholds page** |
| ![Thresholds page](reports/figures/dashboard_thresholds.png)

---

## 🎞️ Presentation

A slide deck summarizing the data, methodology and ML results is in [`Presentations/Flood_Prediction_ML_Presentation.pptx`](Presentations/Flood_Prediction_ML_Presentation.pptx).

---

## 🚀 Getting Started

```bash
# 1. Clone the repository
git clone https://github.com/MIDMahin/Bangladesh_Flood_Prediction_with_ML.git
cd Bangladesh_Flood_Prediction_with_ML

# 2. (Recommended) create a virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the notebooks in order (01 → 09) in Jupyter or VS Code

# 5. Try the live predictor
python "_LIVE Predictor/Python_GUI/Predictor_GUI.py"

# 6. Try the Web App
run.bat
```

To view the Power BI dashboard, open [`Presentations/Numeric_powerbi_presentation.pbix`](Presentations/Numeric_powerbi_presentation.pbix) in **Power BI Desktop**.

---

## ⚠️ Limitations

- Flood labels are sparse and only reliably cover 2012–2026.
- River discharge data is largely missing and only starts in 1997.
- **The dataset is imbalanced** (~5% flood days), which caps precision — the models raise more alarms than there are real floods. Training on more, and more recent/balanced, data would likely help the most.
- All scores use a fixed 0.5 classification threshold; tuning it would trade recall against precision.
- The live predictors only work for dates covered by the stored history (up to the dataset's last recorded day) unless fed fresh daily readings.

##   Future Improvements

- Feed in more recent years of station data as they become available, to rebalance the flood/no-flood ratio.
- Hyperparameter-tune Random Forest and XGBoost (only default/lightly-tuned settings were used).
- Add a proper live data feed (API or manual upload) so the desktop/web predictors can forecast truly new days, not just historical ones.
- Threshold tuning per station to balance precision and recall regionally.

---

##  Credits & Acknowledgements

- Raw station data salvaged and adapted from [**Shahriar Srabon**](https://github.com/Srabon-bot) — thank you for sharing it publicly.
- Built and maintained by **MIDMahin**.

If you use this project, find it helpful, or build on top of it — feel free to give a shout-out to **MIDMahin**. It's not required, but it's always appreciated! ⭐

---

---

---

## 🔗 Connect with Me

### @MIDMahin in every Socials




## 📜 License

This project is open for anyone to use, learn from, fork, or build upon — for personal, academic, or commercial purposes. No formal restrictions are attached. If you do use it, a credit or mention of **MIDMahin** would be appreciated, but it's not a requirement.

---

<p align="center">Made with ☕, 🐼, 📐, 🔢 and a lot of patience for a 76-year-old dataset.</p>
