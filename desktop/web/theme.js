// Follow the OS until the visitor chooses a theme. The override lasts only
// for this preview session, just like zoom and high contrast preferences.
function nameTheme(dark) {
  const control = $("#mode");
  const name = dark ? "Light mode" : "Dark mode";
  control.setAttribute("aria-label", t(name));
  control.title = region.startsWith("en") ? "Switch to " + name.toLowerCase() : t(name);
}

function initTheme() {
  const system = window.matchMedia("(prefers-color-scheme: dark)");
  const control = $("#mode");

  function apply(dark) {
    root.classList.toggle("dark", dark);
    const name = dark ? "Light mode" : "Dark mode";
    control.replaceChildren();
    nameTheme(dark);
    icon(control, name);
  }

  const followSystem = () => apply(system.matches);
  followSystem();
  system.addEventListener("change", followSystem);
  control.onclick = () => {
    system.removeEventListener("change", followSystem);
    apply(!root.classList.contains("dark"));
  };
}
