// Draft, send and reply actions only mutate the selected sample account.
function guide() {
  inspect(
    "Prepare one request",
    "Choose a company you recognise. A real request would share your name and email. Check the destination before preparing the draft. This preview sends nothing.",
  );
  const choices = user.rows.filter((b) => !b.status && !b.excluded);
  if (!choices.length)
    element($("#actions"), "p", "No new requests available. Review your existing requests.");
  for (const b of choices)
    button($("#actions"), b.name, () => {
      modal.close();
      preview(b);
    });
}
function exclude(b) {
  user.undo = { broker: b, original: { ...b } };
  user.previous = null;
  b.excluded = true;
  if (b.status === "draft") Object.assign(b, { status: "", body: "", history: [] });
  draw();
}
function preview(b) {
  if (b.excluded) {
    inspect(
      b.name,
      "Excluded from new requests. Restore to include this broker again.",
      "Restore broker",
      () => {
        if (user.undo?.broker === b) Object.assign(b, user.undo.original);
        b.excluded = false;
        user.undo = null;
      },
    );
    return;
  }
  const next = { "": "Prepare draft", draft: "Simulate sending", sent: "Simulate reply" };
  const content = [
    "To: " + b.email,
    "From: " + user.email,
    ...b.history,
    b.status === "done" ? seed.reply : "",
    b.body,
  ]
    .filter(Boolean)
    .join("\n\n");
  inspect(b.name, content, next[b.status], () => {
    // Only a simulated transition can be reversed. Never imply that sent mail can be recalled.
    user.previous = { broker: b, snapshot: structuredClone(b) };
    user.undo = null;
    if (!b.status) {
      b.status = "draft";
      b.body = "Please delete my personal information and confirm your response.\n\n" + user.name;
      b.history.push("Draft prepared.");
    } else if (b.status === "draft") {
      b.status = "sent";
      b.due = Math.floor(Date.now() / 1000) + 45 * 86400;
      b.history.push("Simulated submission.");
    } else {
      b.status = "done";
      b.history.push("Deletion reported in a sample reply.");
    }
  });
  if (currentPage() === "Brokers")
    button($("#actions"), "Exclude broker", () => {
      modal.close();
      inspect(
        "Exclude " + b.name + "?",
        "This removes any unsent sample draft. Undo is available until the next record change.",
        "Exclude",
        () => exclude(b),
      );
    });
}
function list(rows, search) {
  let field, status;
  const saved = user.filters[currentPage()] ??= { query: "", status: "All statuses" };
  if (search) {
    const filters = element(page, "div", "", "row filters");
    field = element(filters, "input", "");
    field.type = "search";
    field.placeholder = t("Search by broker name");
    field.setAttribute("aria-label", field.placeholder);
    status = element(filters, "select", "");
    status.setAttribute("aria-label", t("Filter by status"));
    const stages = ["All statuses", "Draft", "Awaiting reply", "Resolved"];
    if (currentPage() === "Brokers") stages.push("No request");
    if (rows.some((b) => b.excluded)) stages.push("Excluded");
    for (const name of stages) element(status, "option", name).value = name;
    if (currentPage() === "Requests")
      element(status, "option", "Contacted").value = "Contacted";
    field.value = saved.query;
    status.value = saved.status;
    if (status.selectedIndex < 0) status.selectedIndex = 0;
    status.onchange = filter;
  }
  const box = element(page, "div", "", "records");
  function statusText(b) {
    return b.excluded ? "Excluded" : names[b.status];
  }
  function filter() {
    box.replaceChildren();
    const query = (field?.value || "").trim().toLowerCase();
    if (search) Object.assign(saved, { query: field.value, status: status.value });
    const found = rows.filter(
      (b) =>
        b.name.toLowerCase().includes(query) &&
        (!status?.selectedIndex || statusText(b) === status.value ||
          (status.value === "Contacted" && ["sent", "done"].includes(b.status))),
    );
    for (const b of found) {
      const line = button(box, b.name, () => preview(b), "record");
      // Sample companies have no public domains. Keep their initials decorative.
      const badge = element(line, "span", b.name.slice(0, 1).toUpperCase(), "badge");
      badge.setAttribute("aria-hidden", "true");
      line.prepend(badge);
      if (!b.excluded && b.status) line.dataset.stage = b.status;
      element(line, "span", statusText(b), "pill");
    }
    if (!found.length)
      element(
        box,
        "p",
        rows.length
          ? "No matching brokers."
          : "No requests yet. Choose a company in Brokers to create a sample draft.",
      );
  }
  if (field) field.oninput = filter;
  filter();
}

function overview(records) {
  const hero = element(page, "div", "", "hero");
  const identity = element(hero, "div", "", "overview-identity");
  element(identity, "span", "California · ");
  element(identity, "b", user.name);
  const actions = element(hero, "div", "", "request-actions");
  actions.setAttribute("role", "group");
  actions.setAttribute("aria-label", "Start a request");
  button(actions, "Guide me through a request", guide);
  button(actions, "Browse brokers", () => navigate("Brokers"), "primary");
  const protection = button(hero, "Try encryption", () => navigate("Privacy"), "privacy-link");
  icon(protection, "Privacy");
  if (!records.length) element(page, "p", "Choose a broker to prepare your first sample draft.");
  const metrics = element(page, "div", "", "metrics");
  for (const [title, states] of [
    ["Ready to send", ["draft"]],
    ["Contacted", ["sent", "done"]],
    ["Resolved", ["done"]],
  ]) {
    element(
      button(metrics, title, () => {
        user.filters.Requests = {
          query: "",
          status: title === "Ready to send" ? "Draft" : title,
        };
        navigate("Requests");
      }, "metric " + states[0]),
      "strong",
      records.filter((b) => states.includes(b.status)).length.toLocaleString(region),
    );
  }
  const heading = element(page, "div", "", "row list-heading");
  element(heading, "h2", "Recent requests");
  button(heading, "View all", () => {
    delete user.filters.Requests;
    navigate("Requests");
  }, "push");
  if (root.classList.contains("advanced")) {
    const extra = element(page, "div", "", "commands");
    for (const dest of ["Action centre", "Advocacy", "Privacy"])
      button(extra, dest, () => navigate(dest));
  }
  list(records, false);
}

function brokerList(records, dest) {
  element(page, "p", "Select a company to review its history and try the next step.");
  if (user.previous) {
    const undo = element(page, "div", user.previous.broker.name, "row undo");
    button(undo, "Undo simulation", () => {
      Object.assign(user.previous.broker, user.previous.snapshot);
      user.previous = null;
      draw();
    });
  }
  if (dest === "Brokers" && user.undo) {
    const undo = element(page, "div", user.undo.broker.name + " excluded", "row undo");
    button(undo, "Undo exclusion", () => {
      Object.assign(user.undo.broker, user.undo.original);
      user.undo = null;
      draw();
    });
  }
  list(dest === "Brokers" ? user.rows : records, true);
}

function actionCentre(records) {
  element(page, "h2", "Requests and follow-ups");
  const box = element(page, "div", "", "records");
  const pending = records.filter((b) => !b.excluded && b.status !== "done");
  for (const b of pending.sort((a, b) => (a.due || Infinity) - (b.due || Infinity))) {
    const when = b.due ? regionalDay(b.due * 1000) : "";
    const reason =
      b.status === "draft"
        ? t("Review draft")
        : (b.due * 1000 < Date.now() ? t("Overdue") : t("Awaiting reply")) + " · " + when;
    const line = button(box, b.name + " · " + reason, () => preview(b), "record");
    line.dataset.stage = b.status === "sent" && b.due && b.due * 1000 < Date.now() ? "rose" : b.status;
  }
  if (user.letter && user.letter !== "Answered") {
    const reminder = user.remind
      ? " · Follow up " + regionalDay(user.remind)
      : "";
    const line = button(
      box,
      seed.letter.office + " · " + user.letter + reminder,
      () => navigate("Advocacy"),
      "record",
    );
    line.dataset.stage = user.letter === "Draft" ? "draft" : "sent";
  } else if (!pending.length) element(box, "p", "No pending items.");
  button(page, "Contact representatives", () => navigate("Advocacy"));
}
