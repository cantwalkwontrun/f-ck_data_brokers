// Keep the defaults intact for reset. Capture keys only while editing or testing
// a binding so ordinary browser navigation and typing still work elsewhere.
const shortcuts = { ...seed.shortcuts };
function shortcutTable(box) {
  element(box, "h2", "Keyboard shortcuts");
  element(
    box,
    "p",
    "Select a shortcut and press a combination. Escape cancels. Delete clears it. Try the test field below to see which action would run. Browser shortcuts may take priority.",
  );
  const table = element(box, "table");
  table.setAttribute("aria-label", "Keyboard shortcuts");
  const head = element(element(table, "thead"), "tr");
  for (const name of ["Action", "Shortcut", "Default"]) element(head, "th", name).scope = "col";
  const body = element(table, "tbody");
  const status = element(box, "p", "", "key-status");
  status.setAttribute("role", "status");
  function read(event) {
    if (["Control", "Shift", "Alt", "Meta", "Tab", "Escape"].includes(event.key)) return "";
    event.preventDefault();
    const names = { ArrowLeft: "Left", ArrowRight: "Right", ArrowUp: "Up", ArrowDown: "Down" };
    const key = names[event.key] || (event.key.length === 1 ? event.key.toUpperCase() : event.key);
    return [
      event.metaKey && "Meta",
      event.ctrlKey && "Ctrl",
      event.altKey && "Alt",
      event.shiftKey && key !== "+" && "Shift",
      key,
    ]
      .filter(Boolean)
      .join("+");
  }
  for (const [name, original] of Object.entries(seed.shortcuts)) {
    const row = element(body, "tr");
    element(row, "th", name).scope = "row";
    let recording = false;
    const control = button(element(row, "td"), "", () => {
      recording = true;
      control.textContent = "Press keys";
      status.textContent = "Recording shortcut for " + name;
    });
    function stop() {
      recording = false;
      control.textContent = shortcuts[name] || "Unassigned";
      control.setAttribute("aria-label", "Edit " + name + " shortcut, " + control.textContent);
    }
    stop();
    control.onblur = () => {
      if (recording) {
        stop();
        status.textContent = "Cancelled";
      }
    };
    control.onkeydown = (e) => {
      if (!recording || e.repeat) return;
      if (e.key === "Escape") {
        stop();
        status.textContent = "Cancelled";
        return;
      }
      const keys = read(e);
      if (!keys) return;
      const clear = keys === "Delete";
      if (
        !clear &&
        (!(e.ctrlKey || e.metaKey || e.altKey || /^F([1-9]|1\d|2[0-4])$/.test(keys)) ||
          ["Enter", " "].includes(e.key) ||
          seed.reservedKeys.includes(keys))
      ) {
        status.textContent = "Choose another combination with Ctrl, Alt or Meta, or a function key.";
        return;
      }
      const conflict = Object.keys(shortcuts).find(
        (other) => other !== name && shortcuts[other] === keys,
      );
      if (conflict) {
        status.textContent = "Already assigned to " + conflict;
        return;
      }
      shortcuts[name] = clear ? "" : keys;
      stop();
      status.textContent = name + " · " + control.textContent;
    };
    element(row, "td", original || "Unassigned");
  }
  const test = element(box, "input");
  test.readOnly = true;
  test.placeholder = "Test a shortcut";
  test.setAttribute("aria-label", test.placeholder);
  test.onkeydown = (e) => {
    const keys = read(e);
    if (keys)
      status.textContent =
        keys +
        " · " +
        (Object.keys(shortcuts).find((name) => shortcuts[name] === keys) || "Unassigned");
  };
  button(box, "Restore all defaults", () => {
    Object.assign(shortcuts, seed.shortcuts);
    draw();
  });
}

function settings() {
  const box = card();
  element(box, "h2", "Appearance and accessibility");
  const globe = button(box, t("Language and region") + " · " + region, chooseLanguage);
  icon(globe, "globe");
  element(box, "p", "Changes apply to this tab until you reload.");
  for (const [name, option] of [
    ["Show advanced actions on Overview", "advanced"],
    ["Use purple for resolved requests", "colour-safe"],
    ["Reduce motion", "still"],
    ["High contrast", "contrast"],
    ["Larger controls", "large"],
    ["Use OpenDyslexic font", "dyslexic"],
  ]) {
    const label = element(box, "label", name);
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.checked = root.classList.contains(option);
    checkbox.onchange = () => root.classList.toggle(option, checkbox.checked);
    label.prepend(checkbox);
  }
  const text = element(box, "label", "Text size");
  const scale = element(text, "select");
  for (const size of [100, 115, 130, 150]) scale.add(new Option(size + "%", size));
  scale.value = root.dataset.text || "100";
  scale.onchange = () => {
    root.dataset.text = scale.value;
    document.body.style.fontSize = scale.value + "%";
  };
  element(box, "h2", "Interface zoom");
  const row = element(box, "div", "", "row");
  for (const size of [100, 125, 150, 200]) {
    const control = button(row, size + "%", () => {
      root.style.fontSize = size + "%";
      for (const b of row.children) b.setAttribute("aria-pressed", String(b === control));
    });
    control.setAttribute("aria-pressed", String((root.style.fontSize || "100%") === size + "%"));
  }
  const desktop = card();
  element(desktop, "h2", "Startup and system tray");
  element(
    desktop,
    "p",
    "The desktop app can show a tray icon and minimise or close to the tray. Start with Windows is available in the installed edition. This browser demo cannot change your computer’s settings.",
  );
  element(desktop, "h2", "Workspace protection");
  element(desktop, "p", "Desktop setup offers an encrypted workspace. Backups, session privacy and private reminders are desktop features. Never enter a real passphrase in this demo.");
  button(desktop, "Try encryption", () => navigate("Privacy"));
  shortcutTable(card());
  const mail = card();
  element(mail, "h2", "Mailbox");
  element(mail, "p", "Try a sample diagnostic. No account or network connection is used.");
  button(mail, "Test connection", () =>
    inspect(
      "Mailbox example",
      "No saved mailbox. In the desktop app, choose Configure mailbox or use the manual send page. No connection was attempted.",
    ),
  );
}
