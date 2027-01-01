// These are manual observations, never automatic attestations. Keep only
// fixed choices in tab memory. Reloading clears all results across profiles.
const checks = [
  ["Keyboard", "Use Tab and Shift+Tab to follow focus. Open Search everywhere, then press Escape. Focus should return to the search button."],
  ["Screen reader", "With speech enabled, move between Overview and Requests. Listen for the page name, current section and request status."],
  ["Language", "Switch to a language you know. Check that the sidebar labels make sense and that the sample letter stays unchanged."],
  ["Encryption", "From Overview, try encryption. Encrypt and restore the sample twice. The encrypted text should change and the original should return."],
  ["Profiles", "Add a sample profile. Check that it starts with no requests, then switch back and confirm the first profile still has its history."],
  ["Request history", "Open a draft in Requests. Simulate sending, check the new status, then undo the simulation."],
];
const results = new Map();
let reviewOpen = false;

function reviewChecklist() {
  const box = element(page, "details", "", "card review");
  box.id = "review";
  box.lang = "en";
  box.dir = "ltr";
  box.open = reviewOpen;
  box.ontoggle = () => { if (box.isConnected) reviewOpen = box.open; };
  const summary = element(box, "summary", "Team checklist");
  const count = element(summary, "span", "", "tag");
  element(box, "p", "Try each check, then return to Help to record the result. Only this tab remembers your choices. Reloading clears them.");
  const choices = ["Not tested", "Pass", "Issue", "Skipped"];
  const controls = [];
  for (const [name, instructions] of checks) {
    const row = element(box, "div", "", "review-check");
    const info = element(row, "div");
    const title = element(info, "h3", name);
    title.id = "check-" + controls.length;
    const hint = element(info, "p", instructions);
    hint.id = title.id + "-hint";
    const select = element(row, "select");
    select.setAttribute("aria-labelledby", title.id);
    select.setAttribute("aria-describedby", hint.id);
    for (const choice of choices) select.add(new Option(choice, choice));
    select.value = results.get(name) || choices[0];
    select.onchange = () => {
      if (select.selectedIndex === 0) results.delete(name);
      else results.set(name, select.value);
      update();
    };
    controls.push(select);
  }
  const status = element(box, "p");
  status.setAttribute("role", "status");
  const actions = element(box, "div", "", "row");
  const view = button(actions, "Review results", () => {
    // Build the report from fixed labels only. Never scrape the page, the
    // profile, the locale or the contents of a message for the clipboard.
    const report = ["FDB browser preview", ...checks.map(([name]) =>
      name + ": " + (results.get(name) || choices[0]))].join("\n");
    inspect("Team test results", report);
    $("pre").lang = "en";
    $("pre").dir = "ltr";
    modal.addEventListener("close", () => {
      $("pre").removeAttribute("dir");
      $("pre").removeAttribute("lang");
    }, { once: true });
    const notice = element($("#actions"), "span");
    notice.setAttribute("role", "status");
    button($("#actions"), "Copy results", async () => {
      try {
        await navigator.clipboard.writeText(report);
        notice.textContent = "Copied. Share privately with the team.";
      } catch {
        if (!modal.open || !notice.isConnected) return;
        const range = document.createRange();
        range.selectNodeContents($("pre"));
        const selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        notice.textContent = "Use your device’s Copy command.";
      }
    });
  }, "primary");
  function update() {
    count.textContent = results.size + " of " + checks.length + " recorded";
    view.disabled = !results.size;
    const totals = choices.map((choice) => controls.filter((item) => item.value === choice).length);
    status.textContent = totals[1] + " passed · " + totals[2] + " with issues · " + totals[3] + " skipped · " + totals[0] + " not tested";
  }
  update();
}
