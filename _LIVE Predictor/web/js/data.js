/* Charts on the Data page. Numbers come from /assets/stats.json. */

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

function drawMonths(stats) {
  const name = new Intl.DateTimeFormat(locale(), { month: "short" });
  const bar = (value, scale) => {
    const node = el("i");
    node.style.setProperty("--v", Math.max(value * scale, 2));
    return node;
  };
  document.getElementById("months").replaceChildren(
    ...stats.month_flood.map((flood, m) => {
      const rain = stats.month_rain[m];
      return el(
        "div",
        { className: "month" },
        el("div", { className: "rained" }, bar(rain, 9), fmt(rain, 1)),
        el("span", { textContent: name.format(new Date(2024, m, 15)) }),
        el("div", { className: "flooded" }, fmt(flood, 1), bar(flood, 9.8))
      );
    })
  );
}

function drawSoil(stats) {
  const range = (a, b, digits) => `${fmt(a, digits)}–${fmt(b, digits)}`;
  const rain = [t("soilUnder", { n: fmt(10) }), range(10, 50), range(50, 100), range(100, 200), t("soilOver", { n: fmt(200) })];
  const soil = [t("soilUnder", { n: fmt(0.2, 1) }), range(0.2, 0.3, 1), range(0.3, 0.4, 1), t("soilOver", { n: fmt(0.4, 1) })];
  const head = el("tr", {}, el("th", { textContent: t("soilAxis"), scope: "col" }), ...rain.map((r) => el("th", { textContent: r, scope: "col" })));
  const rows = stats.grid.map((cells, i) =>
    el(
      "tr",
      {},
      el("th", { textContent: soil[i], scope: "row" }),
      ...cells.map((value) => {
        if (value == null) return el("td", { className: "none", textContent: t("tooFew") });
        const cell = el("td", { textContent: `${fmt(value, 1)}%`, className: value > 18 ? "dark" : "" });
        cell.style.setProperty("--v", value);
        return cell;
      })
    )
  );
  document
    .getElementById("soil-grid")
    .replaceChildren(el("caption", { textContent: t("soilCaption") }), el("thead", {}, head), el("tbody", {}, ...rows));
}

function drawStations(stats, stations) {
  const byId = Object.fromEntries(stations.map((s) => [s.station_id, s]));
  const top = stats.stations[0][1];
  document.getElementById("station-bars").replaceChildren(
    ...stats.stations.map(([id, rate]) => {
      const fill = el("i");
      fill.style.setProperty("--v", rate / top);
      return el("li", {}, el("span", { textContent: shortName(byId[id]) }), el("span", { className: "bar" }, fill), el("span", { textContent: `${fmt(rate, 1)}%` }));
    })
  );
}

async function bootData() {
  const [stats, stations] = await Promise.all(["/assets/stats.json", "/api/stations"].map((url) => fetch(url).then((r) => r.json())));
  const draw = () => {
    document.getElementById("n-rows").textContent = fmt(stats.rows);
    document.getElementById("n-stations").textContent = fmt(stations.length);
    document.getElementById("n-observed").textContent = fmt(stats.observed);
    drawMonths(stats);
    drawSoil(stats);
    drawStations(stats, stations);
  };
  draw();
  document.addEventListener("langchange", draw);
}

bootData();
