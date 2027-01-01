// Shared DOM controls. Keep dynamic content in text nodes and icons decorative.
const $ = (selector) => document.querySelector(selector);
const page = $("#page"),
  modal = $("#subject").closest("dialog"),
  root = document.documentElement;

// Display sample mail and user-entered text as text, including strings that look like HTML.
function element(parent, type, text, cls = "") {
  const el = document.createElement(type);
  el.className = cls;
  // Names, addresses, messages and user input are never translation keys.
  const caption =
    ["button", "th", "option", "label"].includes(type) ||
    cls === "pill" || cls === "tag" || cls.startsWith("metric ") ||
    (type === "h2" && cls !== "literal");
  el.textContent = caption ? t(text) : text;
  parent.append(el);
  return el;
}
function button(parent, text, click, cls = "") {
  const b = element(parent, "button", text, cls);
  b.onclick = click;
  if (Object.hasOwn(seed.actionIcons, text) && parent !== $("nav") && cls !== "record")
    icon(b, seed.actionIcons[text]);
  return b;
}

function icon(b, name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(svg.namespaceURI, "path");
  for (const [k, v] of Object.entries({
    d: seed.icons[name],
    stroke: "currentColor",
    "stroke-width": 1.8,
    "stroke-linecap": "round",
    "stroke-linejoin": "round",
    fill: "none",
  }))
    path.setAttribute(k, v);
  if (Object.hasOwn(seed.iconRoles, name))
    svg.style.setProperty("--symbol", "var(--" + seed.iconRoles[name] + ")");
  svg.append(path);
  b.prepend(svg);
}
// Reuse one modal. Clear the previous action before opening another record, since
// each button closes over the selected record and the operation being simulated.
function inspect(title, body, action, fn) {
  $("#subject").textContent = title;
  $("pre").textContent = body;
  $("#actions").replaceChildren();
  if (action)
    button(
      $("#actions"),
      action,
      () => {
        modal.close();
        fn();
        draw();
      },
      "primary",
    );
  modal.showModal();
}

function card() {
  return element(page, "section", "", "card");
}
