// Install shell listeners once, after all feature renderers are defined.
let trail = ["Overview"],
  pos = 0;

function currentPage() {
  return trail[pos];
}

function resetNavigation() {
  trail = ["Overview"];
  pos = 0;
  draw();
}

// Discard forward history on a new branch. Back and Forward only move the cursor.
function navigate(dest) {
  if (trail[pos] !== dest) {
    trail.splice(++pos);
    trail.push(dest);
  }
  draw();
}
const navigation = new Map();
for (const name of seed.pages) {
  const b = button($("nav"), name, () => navigate(name));
  navigation.set(name, b);
  if (name === "Advocacy") element($("nav"), "hr", "");
  icon(b, name);
}

// Brokers and Requests present the same records through different filters.
const renderers = {
  Overview: overview,
  Brokers: brokerList,
  Requests: brokerList,
  "Action centre": actionCentre,
  Privacy: privacy,
  Profiles: profiles,
  Advocacy: advocacy,
  Settings: settings,
  Tools: tools,
  Credits: credits,
  Help: help,
};

// Replace only the page contents. Navigation, the modal and the header persist,
// so install their listeners once outside this function.
function draw() {
  const dest = trail[pos],
    records = user.rows.filter((b) => b.status);
  translateShell();
  $("#back").disabled = pos === 0;
  $("#forward").disabled = pos === trail.length - 1;
  const account = $("#account");
  avatar(account, user.picture);
  element(account, "span", user.label);
  account.title = user.label;
  navigation.forEach((b, name) => {
    if (b.lastChild.textContent !== t(name)) b.lastChild.textContent = t(name);
    if (name === dest) b.setAttribute("aria-current", "page");
    else b.removeAttribute("aria-current");
  });
  $("h1").textContent = t(dest);
  page.replaceChildren();
  renderers[dest](records, dest);
}
for (const name of ["Back", "Forward"]) {
  const b = $("#" + name.toLowerCase());
  b.replaceChildren();
  icon(b, name);
}
$("#close").onclick = () => modal.close();
$("#back").onclick = () => {
  pos--;
  draw();
};
$("#forward").onclick = () => {
  pos++;
  draw();
};
$("#account").onclick = () => navigate("Profiles");
icon($("#language"), "globe");
$("#language").onclick = chooseLanguage;
initWorkspace();
initTheme();
$("#reset").onclick = () => location.reload();
draw();
