const HORIZONS = ["24H", "48H", "72H"];
const READINGS = ["rainfall_local_mm", "rainfall_upstream_mm", "soil_moisture_local", "river_discharge_m3s"];
const DIGITS = { rainfall_local_mm: 1, rainfall_upstream_mm: 1, soil_moisture_local: 3, river_discharge_m3s: 0 };

const $ = (id) => document.getElementById(id);
const state = { stations: [], map: null, record: null, mapScores: {}, mapDate: null, result: null, status: "idle", request: 0 };

async function getJson(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) throw new Error((await response.json().catch(() => ({}))).detail || response.statusText);
  return response.json();
}

function currentStation() {
  return state.stations.find((s) => s.station_id === $("station").value);
}

/* Text that depends on the station, the date or the last result. */
function renderText() {
  const station = currentStation();
  $("question").textContent = t("question", { name: shortName(station) });
  $("river").textContent = t("onRiver", { river: currentLang() === "bn" ? station.river_bn : station.river_en });

  const rec = state.record;
  if (rec) {
    const key = rec.date === rec.requested_date ? "readingsFrom" : "readingsOlder";
    $("source").textContent = t(key, { date: fmtDate(rec.date) });
  }
  $("map-date").textContent = state.mapDate ? t("mapDate", { date: fmtDate(state.mapDate) }) : "";
  renderResult();
}

function renderResult() {
  const { result, status } = state;
  $("outcome").classList.toggle("old", status === "changed" || Boolean(result?.warning));
  HORIZONS.forEach((h) => {
    const score = result?.scores[h];
    const water = $(`water-${h}`);
    water.className = `water ${score ? score.risk : "empty"}`;
    water.style.setProperty("--level", score ? Math.max(score.score * 100, 1) : 0);
    $(`risk-${h}`).className = score?.risk || "";
    $(`risk-${h}`).textContent = score ? t(score.risk) : "";
    if (!score) $(`score-${h}`).textContent = "–";
    else if (status !== "rising") $(`score-${h}`).textContent = `${fmt(score.percent)}%`;
  });

  const alert = $("alert");
  alert.hidden = true;
  if (status === "error") {
    $("verdict").textContent = t("failed");
  } else if (!result) {
    $("verdict").textContent = t("idle");
  } else if (status === "changed") {
    $("verdict").textContent = t("changed");
  } else {
    const top = HORIZONS.reduce((a, b) => (result.scores[b].score > result.scores[a].score ? b : a));
    const key = result.warning ? "unreliable" : `verdict${result.scores[top].risk}`;
    $("verdict").textContent = t(key, { hours: fmt(parseInt(top, 10)) });
    if (result.warning) {
      alert.hidden = false;
      alert.textContent = result.history_end
        ? t("stale", { date: fmtDate(result.history_end), days: fmt(result.gap_days) })
        : t("noHistory");
    }
  }
}

function countUp(result) {
  const start = performance.now();
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const step = (now) => {
    if (state.result !== result || state.status !== "rising") return;
    const done = reduce ? 1 : Math.min((now - start) / 900, 1);
    const eased = 1 - (1 - done) ** 3;
    HORIZONS.forEach((h) => ($(`score-${h}`).textContent = `${fmt(Math.round(result.scores[h].percent * eased))}%`));
    if (done < 1) return requestAnimationFrame(step);
    state.status = "shown";
    $("gauges").classList.remove("rising");
  };
  $("gauges").classList.add("rising");
  requestAnimationFrame(step);
}

function syncSlider(id) {
  const slider = document.querySelector(`[data-for="${id}"]`);
  if (!slider) return;
  slider.value = $(id).value || 0;
  slider.style.setProperty("--p", `${(slider.value / slider.max) * 100}%`);
}

function fillReadings() {
  READINGS.forEach((id) => {
    const value = state.record?.[id];
    $(id).value = value == null ? "" : Number(value.toFixed(DIGITS[id]));
    syncSlider(id);
  });
}

function markChanged() {
  if (state.result) state.status = "changed";
  renderResult();
}

function fillStations() {
  const select = $("station");
  const keep = select.value;
  const sorted = [...state.stations].sort((a, b) => placeName(a).localeCompare(placeName(b), currentLang()));
  select.replaceChildren(...sorted.map((s) => new Option(placeName(s), s.station_id)));
  if (keep) select.value = keep;
}

function fail() {
  state.status = "error";
  renderResult();
}

/* Load stored readings, and new map colours when the date changed. */
async function load({ newDate }) {
  const request = ++state.request;
  const date = $("date").value;
  if (!date) return;
  state.result = null;
  state.status = "idle";
  state.map.setSelected($("station").value);
  state.map.setScores(state.mapScores);
  renderText();
  try {
    const [record, scores] = await Promise.all([
      getJson(`/api/record?station_id=${$("station").value}&date=${date}`),
      newDate ? getJson(`/api/map-scores?date=${date}`) : null,
    ]);
    if (request !== state.request) return;
    state.record = record;
    if (scores) {
      state.mapScores = Object.fromEntries(scores.stations.map((s) => [s.station_id, s]));
      state.mapDate = scores.used_date;
      state.map.setScores(state.mapScores);
    }
    fillReadings();
    renderText();
  } catch {
    if (request === state.request) fail();
  }
}

function selectStation(id) {
  if (id === $("station").value) return;
  $("station").value = id;
  stationChanged();
}

function stationChanged() {
  replay($("question"), "swap");
  load({ newDate: false });
}

async function predict(event) {
  event.preventDefault();
  const body = { station_id: $("station").value, date: $("date").value };
  READINGS.forEach((id) => (body[id] = $(id).value === "" ? null : Number($(id).value)));
  const request = ++state.request;
  $("predict").disabled = true;
  try {
    const result = await getJson("/api/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (request !== state.request) return;
    state.result = result;
    state.status = "rising";
    renderResult();
    countUp(result);
    if (!result.warning) state.map.setScores({ ...state.mapScores, [result.station_id]: result.scores });
  } catch {
    if (request === state.request) fail();
  } finally {
    $("predict").disabled = false;
  }
}

async function boot() {
  try {
    const [meta, stations] = await Promise.all([getJson("/api/meta"), getJson("/api/stations")]);
    state.stations = stations;
    fillStations();
    $("station").value = meta.default_station;
    $("date").value = meta.default_date;
    $("date").min = meta.min_date;
    $("date").max = "2028-12-31";
    state.map = new StationMap($("map"), stations, selectStation);
    await state.map.build();
  } catch {
    return fail();
  }
  await load({ newDate: true });

  $("station").addEventListener("change", stationChanged);
  $("date").addEventListener("change", () => load({ newDate: true }));
  $("predict-form").addEventListener("submit", predict);
  $("fill").addEventListener("click", () => {
    fillReadings();
    markChanged();
  });
  READINGS.forEach((id) =>
    $(id).addEventListener("input", () => {
      syncSlider(id);
      markChanged();
    })
  );
  document.querySelectorAll("[data-for]").forEach((slider) =>
    slider.addEventListener("input", () => {
      $(slider.dataset.for).value = slider.value;
      syncSlider(slider.dataset.for);
      markChanged();
    })
  );
  setupSwitch(document.querySelector(".switch"), (h) => state.map.setHorizon(h));
  document.addEventListener("langchange", () => {
    fillStations();
    state.map.translate();
    renderText();
  });
}

boot();
