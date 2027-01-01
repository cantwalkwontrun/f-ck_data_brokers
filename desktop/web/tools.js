// Local diagnostics and the privacy summary only read fictional records.
function privacy(records) {
  protectionDemo();
  const box = card();
  element(box, "h2", "Your sample profile");
  element(box, "p", user.name + " · " + user.email + " · California");
  element(box, "p", "Fictional records stay in this tab. Reset the demo to discard your changes.");
  element(box, "h2", "Simulated sharing");
  element(
    box,
    "p",
    records.filter((b) => ["sent", "done"].includes(b.status)).length +
      " brokers contacted · " +
      (["Sent", "Answered"].includes(user.letter) ? 1 : 0) +
      " representative letters marked sent",
  );
  element(
    box,
    "p",
    "Desktop users can choose an encrypted workspace or make encrypted backups. Regular files and browser exports are readable. Optional address lookups contact external services. You submit representative letters yourself.",
  );
  const commands = element(box, "div", "", "commands");
  button(commands, "Review requests", () => navigate("Requests"));
  button(commands, "Review representatives", () => navigate("Advocacy"));
}

function tools() {
  const box = card();
  element(box, "h2", "Desktop tools");
  element(
    box,
    "p",
    "Mailbox checks, registry refreshes and updates require the desktop app. Try these local simulations.",
  );
  const commands = element(box, "div", "", "commands");
  button(commands, "Check a sample reply", () => inspect("Sample reply", seed.reply));
  button(commands, "Review requests", () => navigate("Requests"));
}
