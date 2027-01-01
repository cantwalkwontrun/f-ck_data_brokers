// Display the shared FAQ and credits from the desktop export.
function helpGuide(box) {
  element(box, "h2", "Frequently asked questions");
  const search = element(box, "input");
  search.type = "search";
  search.placeholder = "Search all questions and answers";
  search.setAttribute("aria-label", "Search help");
  let expanded = false;
  const more = button(box, "", () => {
    expanded = !expanded;
    filter();
  });
  const entries = seed.questions.map(([question, answer]) => {
    const section = element(box, "section");
    element(section, "h3", question);
    element(section, "p", answer);
    return { section, text: (question + " " + answer).toLowerCase() };
  });
  const status = element(box, "p");
  status.setAttribute("role", "status");
  function filter() {
    const terms = search.value.toLowerCase().trim().split(/\s+/).filter(Boolean);
    let matches = 0;
    entries.forEach(({ section, text }, i) => {
      const visible = terms.length
        ? terms.every((term) => text.includes(term))
        : expanded || i < seed.questionLimit;
      section.hidden = !visible;
      if (visible) matches++;
    });
    status.textContent = !matches
      ? "No matching questions. Try fewer words or clear the search."
      : terms.length
        ? matches + " found"
        : "";
    more.hidden = Boolean(terms.length);
    more.textContent = expanded ? "Show fewer questions" : "Show all " + entries.length + " questions";
    more.setAttribute("aria-expanded", String(expanded));
  }
  search.oninput = filter;
  filter();
}

function credits() {
  for (const [title, detail] of seed.credits) {
    const box = card();
    element(box, "h2", title);
    element(box, "p", detail);
  }
  element(
    page,
    "p",
    "Project and community links are available in the desktop app. This preview stays offline.",
  );
}

function help() {
  reviewChecklist();
  helpGuide(card());
  button(page, "Credits and links", () => navigate("Credits"));
  const box = card();
  element(box, "h2", "About this preview");
  element(
    box,
    "p",
    "Based on FDB by @gary23w and contributors. This browser simulation uses fictional records. The desktop app runs the actual Python workflows.",
  );
  element(
    box,
    "p",
    "Use Tab to navigate, Enter to select and Escape to close a preview. Reload to clear all changes.",
  );
}
