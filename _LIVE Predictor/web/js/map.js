const SVG_NS = "http://www.w3.org/2000/svg";
const MAP_BOX = { west: 88.0, east: 92.72, south: 20.55, north: 26.68 };
const MAP_SCALE = 110; // drawing units per degree of latitude
const LON_SHRINK = Math.cos((23.6 * Math.PI) / 180);

const MAP_LABELS = [
  { key: "riverJamuna", lon: 89.82, lat: 24.86 },
  { key: "riverPadma", lon: 89.2, lat: 24.13 },
  { key: "riverMeghna", lon: 91.08, lat: 23.86 },
  { key: "riverSurma", lon: 90.93, lat: 24.78 },
  { key: "riverTeesta", lon: 88.92, lat: 25.7 },
  { key: "bay", lon: 90.3, lat: 21.2, cls: "sea" },
  { key: "india", lon: 88.0, lat: 23.1, cls: "country" },
];

function project(lon, lat) {
  return [(lon - MAP_BOX.west) * LON_SHRINK * MAP_SCALE, (MAP_BOX.north - lat) * MAP_SCALE];
}

function toPath(points, close) {
  return "M" + points.map(([lon, lat]) => project(lon, lat).map((v) => v.toFixed(1)).join(",")).join("L") + (close ? "Z" : "");
}

function svgNode(parent, tag, attrs) {
  const node = document.createElementNS(SVG_NS, tag);
  Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, value));
  parent.appendChild(node);
  return node;
}

/* The drawing is built once. Later changes only update classes and transforms,
   so the browser can animate between states. */
class StationMap {
  constructor(svg, stations, onSelect) {
    this.svg = svg;
    this.panel = svg.parentElement;
    this.stations = new Map(stations.map((s) => [s.station_id, s]));
    this.onSelect = onSelect;
    this.horizon = "24H";
    this.selected = null;
    this.hovered = null;
    this.scores = {};
    this.dots = new Map();
    this.label = this.panel.appendChild(Object.assign(document.createElement("div"), { className: "tip", hidden: true }));
    this.hoverLabel = this.panel.appendChild(Object.assign(document.createElement("div"), { className: "tip quick" }));
  }

  async build() {
    const shapes = await fetch("/assets/map.json").then((r) => r.json());
    const [width, height] = project(MAP_BOX.east, MAP_BOX.south);
    this.svg.setAttribute("viewBox", `0 0 ${width.toFixed(0)} ${height.toFixed(0)}`);

    svgNode(this.svg, "path", { class: "abroad", d: shapes.abroad.map((r) => toPath(r, true)).join("") });
    svgNode(this.svg, "path", { class: "land", d: shapes.land.map((r) => toPath(r, true)).join("") });
    shapes.rivers.forEach((river) =>
      svgNode(this.svg, "path", { class: "river", d: toPath(river.p), "stroke-width": river.w, pathLength: 1 })
    );
    this.texts = MAP_LABELS.map((item) => {
      const [x, y] = project(item.lon, item.lat);
      return [svgNode(this.svg, "text", { class: `map-text ${item.cls || ""}`, x, y }), item.key];
    });
    this.ring = svgNode(this.svg, "circle", { class: "ring", r: 14 });
    this.stations.forEach((station, id) => {
      const [cx, cy] = project(station.lon, station.lat);
      this.dots.set(id, svgNode(this.svg, "circle", { class: "dot", cx, cy }));
    });

    this.svg.addEventListener("click", (event) => this.onSelect(this.nearest(event).id));
    this.svg.addEventListener("pointermove", (event) => {
      const near = this.nearest(event);
      this.setHover(near.distance < 26 ? near.id : null);
    });
    this.svg.addEventListener("pointerleave", () => this.setHover(null));
    new ResizeObserver(() => this.placeLabels()).observe(this.panel);
    this.translate();
  }

  nearest(event) {
    const p = new DOMPoint(event.clientX, event.clientY).matrixTransform(this.svg.getScreenCTM().inverse());
    let best = { id: null, distance: Infinity };
    this.stations.forEach((station, id) => {
      const [x, y] = project(station.lon, station.lat);
      const distance = Math.hypot(x - p.x, y - p.y);
      if (distance < best.distance) best = { id, distance };
    });
    return best;
  }

  setScores(scores) {
    this.scores = scores;
    this.paint();
  }

  setHorizon(horizon) {
    this.horizon = horizon;
    this.paint();
  }

  setSelected(id) {
    this.selected = id;
    const station = this.stations.get(id);
    const [x, y] = project(station.lon, station.lat);
    this.ring.style.transform = `translate(${x}px, ${y}px)`;
    this.placeLabels();
  }

  setHover(id) {
    if (id === this.hovered) return;
    this.dots.get(this.hovered)?.classList.remove("hover");
    this.dots.get(id)?.classList.add("hover");
    this.hovered = id;
    this.placeLabels();
  }

  paint() {
    this.dots.forEach((dot, id) => {
      dot.classList.remove("LOW", "WATCH", "HIGH");
      const risk = this.scores[id]?.[this.horizon]?.risk;
      if (risk) dot.classList.add(risk);
    });
    this.placeLabels();
  }

  translate() {
    this.texts.forEach(([node, key]) => (node.textContent = t(key)));
    this.placeLabels();
  }

  placeLabels() {
    if (this.selected) this.fillLabel(this.label, this.selected);
    const showHover = this.hovered && this.hovered !== this.selected;
    if (showHover) this.fillLabel(this.hoverLabel, this.hovered);
    this.hoverLabel.classList.toggle("on", Boolean(showHover));
  }

  fillLabel(node, id) {
    const station = this.stations.get(id);
    const score = this.scores[id]?.[this.horizon];
    const name = document.createElement("strong");
    name.textContent = shortName(station);
    node.replaceChildren(name, score ? `${fmt(score.percent)}%, ${t(score.risk)}` : "");
    node.hidden = false;

    const [x, y] = project(station.lon, station.lat);
    const at = new DOMPoint(x, y).matrixTransform(this.svg.getScreenCTM());
    const panel = this.panel.getBoundingClientRect();
    const px = at.x - panel.left;
    const flip = px + 24 + node.offsetWidth > panel.width - 8;
    const left = flip ? px - 20 - node.offsetWidth : px + 20;
    node.style.transform = `translate(${left.toFixed(1)}px, ${(at.y - panel.top - node.offsetHeight / 2).toFixed(1)}px)`;
  }
}
