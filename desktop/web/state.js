// Reloading clears every local edit. Sample accounts own independent histories.
const names = { draft: "Draft", sent: "Awaiting reply", done: "Resolved", "": "No request" };
// Each account needs its own mutable broker rows. Keep the first account's
// sample activity separate from the empty profile used in switching tests.
function sampleAccount(number) {
  const i = number - 1;
  const [, name, email] = seed.people[i] || [
    "",
    "Sample " + number,
    "profile" + number + "@example.org",
  ];
  return {
    number,
    label: email,
    name,
    email,
    picture: "",
    undo: null,
    filters: {},
    letter: i ? "" : "Draft",
    rows: seed.brokers.map((b) => ({
      ...b,
      excluded: false,
      due: i ? 0 : b.due,
      status: i ? "" : b.status,
      body: i ? "" : b.body,
      history: i ? [] : b.history,
    })),
  };
}
const accounts = [sampleAccount(1)];
let user = accounts[0];

function activate(account) {
  user.undo = null;
  user = account;
  resetNavigation();
}
