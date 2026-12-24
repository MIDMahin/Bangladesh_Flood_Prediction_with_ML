/* Shared by every page: language, current nav item, scroll reveal. */

function replay(node, className) {
  node.classList.remove(className);
  void node.offsetWidth; // restart the animation
  node.classList.add(className);
}

function setupSwitch(node, onChange) {
  const buttons = [...node.querySelectorAll("button")];
  buttons.forEach((button, index) =>
    button.addEventListener("click", () => {
      node.style.setProperty("--at", index);
      buttons.forEach((b) => b.setAttribute("aria-pressed", b === button));
      onChange(button.dataset.horizon);
    })
  );
}

function setupReveal() {
  const observer = new IntersectionObserver(
    (entries) =>
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add("in");
        observer.unobserve(entry.target);
      }),
    { threshold: 0.12 }
  );
  document.querySelectorAll(".reveal").forEach((node) => observer.observe(node));
}

document.querySelector(`nav a[href="${location.pathname}"]`)?.setAttribute("aria-current", "page");
document.querySelector(".lang-toggle").addEventListener("click", toggleLang);
applyI18n();
setupReveal();
