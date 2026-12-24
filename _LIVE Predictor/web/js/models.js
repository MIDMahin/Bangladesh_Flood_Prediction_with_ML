/* Test scores from reports/comparison_all_results.csv, observed labels only.
   Column order: PR-AUC, ROC-AUC, precision, recall, F1. */
const SCORES = {
  "24H": { XGBoost: [0.3644, 0.904, 0.196, 0.7446, 0.3104], "Random Forest": [0.3238, 0.9039, 0.1757, 0.8234, 0.2896], "Logistic Regression": [0.3472, 0.886, 0.1179, 0.8938, 0.2084] },
  "48H": { XGBoost: [0.3573, 0.8917, 0.2127, 0.8096, 0.3368], "Random Forest": [0.3289, 0.8897, 0.192, 0.8813, 0.3154], "Logistic Regression": [0.3435, 0.8701, 0.1454, 0.9105, 0.2508] },
  "72H": { XGBoost: [0.3597, 0.8764, 0.2297, 0.8239, 0.3593], "Random Forest": [0.323, 0.8737, 0.207, 0.892, 0.336], "Logistic Regression": [0.3334, 0.8535, 0.1705, 0.9254, 0.288] },
};
const MODELS = ["XGBoost", "Random Forest", "Logistic Regression"];
let horizon = "24H";
let importance = null;

function buildWaffles() {
  document.querySelectorAll(".waffle").forEach((waffle) => {
    for (let i = 0; i < 100; i++) {
      const dot = document.createElement("i");
      dot.style.setProperty("--i", i);
      waffle.appendChild(dot);
    }
  });
}

function fillWaffle(id, share, titleKey) {
  const count = Math.round(share * 100);
  document.getElementById(`${id}-title`).textContent = t(titleKey, { n: fmt(count) });
  [...document.getElementById(id).children].forEach((dot, i) => dot.classList.toggle("on", i < count));
}

/* Rows stay in place so bar lengths can animate when the window changes. */
function drawScores() {
  document.querySelectorAll("#scores tbody tr").forEach((row, r) => {
    row.querySelectorAll("td").forEach((cell, c) => {
      const column = MODELS.map((m) => SCORES[horizon][m][c]);
      cell.querySelector("span").textContent = fmt(column[r], 3);
      cell.classList.toggle("best", column[r].toFixed(3) === Math.max(...column).toFixed(3));
      cell.querySelector(".bar i").style.setProperty("--v", column[r]);
    });
  });
}

function drawImportance() {
  if (!importance) return;
  const items = importance[horizon];
  document.querySelectorAll("#top-features li").forEach((row, i) => {
    const [name, share] = items[i];
    row.children[0].textContent = t(`f_${name}`);
    row.querySelector(".bar i").style.setProperty("--v", share / 25);
    row.children[2].textContent = `${fmt(share, 1)}%`;
  });
}

function drawModels() {
  const [, , precision, recall] = SCORES[horizon].XGBoost;
  fillWaffle("caught", recall, "ofFloods");
  fillWaffle("real", precision, "ofAlerts");
  drawScores();
  drawImportance();
}

document.querySelector("#scores tbody").innerHTML = MODELS.map(
  (m) => `<tr><th scope="row">${m}</th>${'<td><span></span><div class="bar"><i></i></div></td>'.repeat(5)}</tr>`
).join("");
document.getElementById("top-features").innerHTML = '<li><span></span><span class="bar"><i></i></span><span></span></li>'.repeat(8);
buildWaffles();
drawModels();
setupSwitch(document.querySelector(".switch"), (h) => {
  horizon = h;
  drawModels();
});
document.addEventListener("langchange", drawModels);
fetch("/assets/stats.json")
  .then((r) => r.json())
  .then((stats) => {
    importance = stats.importance;
    drawImportance();
  });
