// Representative letters have their own lifecycle, separate from broker mail.
function advocacy() {
  const box = card();
  element(box, "h2", seed.letter.office);
  element(
    box,
    "p",
    "Representative letters stay separate from broker requests. This example has no recipient address.",
  );
  // The sample advances only after confirmation. Dates on the representative
  // reminder use browser milliseconds, while broker due dates use Unix seconds.
  const transitions = {
    "": ["Create draft", "Draft"],
    Draft: ["Simulate submission", "Sent"],
    Sent: ["Simulate answer", "Answered"],
    Answered: ["Reopen", "Sent"],
  };
  const [caption, next] = transitions[user.letter];
  const body = seed.letter.body
    .replaceAll(accounts[0].name, user.name)
    .replaceAll(accounts[0].email, user.email);
  button(
    box,
    (user.letter || "Preview") + " · Review letter",
    () => {
      inspect(seed.letter.subject, body, caption, () => {
        user.undo = null;
        if (user.letter === "Draft") user.remind = Date.now() + 30 * 86400000;
        user.letter = next;
      });
    },
    "primary",
  );
}
