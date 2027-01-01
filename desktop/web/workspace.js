// Keep demo navigation and search local to the current tab. Never index message bodies.
function searchEverywhere() {
  const dialog = $("#finder");
  dialog.replaceChildren();
  const title = element(dialog, "h2", "Search everywhere");
  title.id = "finder-title";
  const input = element(dialog, "input");
  input.type = "search";
  input.placeholder = "Pages, brokers, requests, offices and help";
  input.setAttribute("aria-label", input.placeholder);
  const results = element(dialog, "div", "", "results");
  const items = seed.pages.map((name) => [t(name), () => navigate(name)]);
  items.push(["Try encryption · Backup and restore", () => navigate("Privacy")]);
  items.push(["Team checklist", () => {
    navigate("Help");
    const panel = $("#review");
    panel.open = true;
    panel.querySelector("summary").focus();
  }]);
  for (const broker of user.rows) {
    items.push([t(broker.status ? "Requests" : "Brokers") + " · " + broker.name, () => preview(broker)]);
  }
  items.push([seed.letter.office, () => navigate("Advocacy")]);
  for (const name of ["Language and region", "Keyboard shortcuts", "Appearance and accessibility"]) {
    items.push([t(name), () => name === "Language and region" ? chooseLanguage() : navigate("Settings")]);
  }
  for (const [question, answer] of seed.questions) {
    items.push([question, () => inspect(question, answer)]);
  }
  function filter() {
    results.replaceChildren();
    const words = input.value.trim().toLowerCase().split(/\s+/);
    for (const [name, open] of items) {
      if (words.every((word) => name.toLowerCase().includes(word))) {
        button(results, name, () => {
          dialog.close();
          open();
        });
      }
    }
    if (!results.childElementCount) element(results, "p", "No matches. Try a shorter search.");
  }
  input.oninput = filter;
  input.onkeydown = (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      results.querySelector("button")?.click();
    }
  };
  filter();
  button(dialog, "Close", () => dialog.close(), "push");
  dialog.showModal();
  input.focus();
}

function initWorkspace() {
  const toggle = $("#collapse");
  icon(toggle, "sidebar");
  toggle.onclick = () => {
    const hidden = root.classList.toggle("collapsed");
    toggle.setAttribute("aria-expanded", String(!hidden));
  };
  icon($("#find"), "search");
  $("#find").onclick = searchEverywhere;
  document.addEventListener("keydown", (event) => {
    if (event.repeat || document.querySelector("dialog[open]") ||
        event.target.matches("input, textarea, select, table button")) return;
    const combination = [event.metaKey && "Meta", event.ctrlKey && "Ctrl", event.altKey && "Alt",
      event.shiftKey && "Shift", event.key.toUpperCase()].filter(Boolean).join("+");
    if (combination === shortcuts["Search everywhere"]) {
      event.preventDefault();
      searchEverywhere();
    }
  });
}
