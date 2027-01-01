// The browser exposes its own preferred language, which may differ from the OS.
// Match scripts before regions. Never use simplified text for traditional Chinese.
function browserRegion() {
  const locale = new Intl.Locale(navigator.language).maximize();
  const candidates = Object.keys(seed.regions).filter((tag) => {
    const entry = new Intl.Locale(tag).maximize();
    return entry.language === locale.language && entry.script === locale.script;
  });
  return candidates.find((tag) => tag.endsWith("-" + locale.region)) || candidates[0] || "en";
}
const systemTag = browserRegion();
let preference = "system";
let region = systemTag;

function t(key) {
  const strings = seed.translations[seed.regions[region].pack];
  return strings && Object.hasOwn(strings, key) ? strings[key] : key;
}
function regionalDay(milliseconds) {
  const day = new Date(milliseconds);
  if (region === "en") return day.toISOString().slice(0, 10);
  return day.toLocaleDateString(region, { timeZone: "UTC" });
}

// Reuse a single modal from Settings and the header. Populate only on demand.
function chooseLanguage() {
  const dialog = $("#languages");
  dialog.replaceChildren();
  const title = element(dialog, "h2", t("Language and region"));
  title.id = "language-title";
  const search = element(dialog, "input");
  search.type = "search";
  search.placeholder = t("Search") + " · English, français, ar-EG";
  search.setAttribute("aria-label", t("Search"));
  const list = element(dialog, "select");
  list.size = 8;
  list.setAttribute("aria-labelledby", title.id);
  const options = [["system", "System · " + seed.regions[systemTag].name], ...Object.entries(seed.regions).map(([tag, entry]) => {
    const hint = entry.pack === "en" ? "" : " · " + t(entry.pack ? "Automatic translation" : "Regional formats only");
    return [tag, entry.name + hint];
  })];
  element(dialog, "p", "Translations are partial and machine-generated. Missing text stays in English. Letters are unchanged.").lang = "en";
  const actions = element(dialog, "div", "", "row");
  button(actions, "Cancel", () => dialog.close(), "push");
  const save = button(actions, "Save", () => {
    if (!list.value) return;
    preference = list.value;
    region = preference === "system" ? systemTag : preference;
    dialog.close();
    draw();
    $("#language").focus();
  }, "primary");
  function filter() {
    const query = search.value.toLowerCase().trim();
    const matches = options.filter(([, label]) => label.toLowerCase().includes(query));
    list.replaceChildren(...matches.map(([tag, label]) => new Option(label, tag)));
    list.selectedIndex = Math.max(0, matches.findIndex(([tag]) => tag === preference));
    save.disabled = !matches.length;
  }
  search.oninput = filter;
  search.onkeydown = (event) => {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      list.focus();
    }
    if (event.key === "Enter" && list.options.length === 1) save.click();
  };
  list.onkeydown = (event) => {
    if (event.key === "Enter") save.click();
  };
  list.ondblclick = () => save.click();
  filter();
  dialog.showModal();
  list.selectedOptions[0]?.scrollIntoView({ block: "nearest" });
  search.focus();
}

// Keep text nodes separate from SVGs and editable fields when relabelling the shell.
function translateShell() {
  const entry = seed.regions[region];
  root.lang = entry.pack ? region : "en";
  root.dir = entry.rtl ? "rtl" : "ltr";
  for (const el of document.querySelectorAll("[data-caption]")) {
    el.dataset.caption ||= el.firstChild.textContent;
    el.firstChild.textContent = t(el.dataset.caption);
  }
  for (const [id, key] of [["back", "Back"], ["forward", "Forward"], ["language", "Language and region"]]) {
    const el = $("#" + id);
    el.title = t(key);
    el.setAttribute("aria-label", el.title);
  }
  nameTheme(root.classList.contains("dark"));
}
