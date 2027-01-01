// This exercise operates only on a fixed example. Never feed user data, photos,
// clipboard contents or a real desktop archive into the browser preview.
function protectionDemo() {
  const panel = card();
  panel.classList.add("protection");
  const heading = element(panel, "h2", "Try encryption");
  icon(heading, "Privacy");
  element(panel, "p", "Encrypt a fictional record, then restore it. The browser uses a temporary key. Nothing is uploaded or saved.");
  const sample = "Maple Signal · Draft · avery@example.com";
  const output = element(panel, "div", sample, "sample-record");
  output.dir = "ltr";
  const feedback = element(panel, "p", "Ready to encrypt the sample.");
  feedback.setAttribute("role", "status");
  const actions = element(panel, "div", "", "row");
  let sealed = null;
  const run = button(actions, "Encrypt sample", async () => {
    run.disabled = true;
    try {
      if (!sealed) {
        // A new non-exportable key and IV are used for each exercise. The
        // desktop format additionally derives a key from a passphrase.
        const key = await crypto.subtle.generateKey({ name: "AES-GCM", length: 256 }, false, ["encrypt", "decrypt"]);
        const params = { name: "AES-GCM", iv: crypto.getRandomValues(new Uint8Array(12)) };
        const bytes = await crypto.subtle.encrypt(params, key, new TextEncoder().encode(sample));
        sealed = { key, params, bytes };
        output.textContent = btoa(String.fromCharCode(...new Uint8Array(bytes)));
        feedback.textContent = "Encrypted with AES-256-GCM. Restore to check the original text.";
        run.textContent = "Restore sample";
      } else {
        const { key, params, bytes } = sealed;
        const original = await crypto.subtle.decrypt(params, key, bytes);
        const text = new TextDecoder().decode(original);
        if (text !== sample) throw Error();
        output.textContent = text;
        feedback.textContent = "Restored and verified. The text matches the original.";
        sealed = null;
        run.textContent = "Encrypt sample";
      }
    } catch {
      feedback.textContent = "This browser could not complete the check. Try a current browser over HTTPS.";
    } finally {
      run.disabled = false;
      if (run.isConnected) run.focus();
    }
  }, "primary");
  button(actions, "Desktop instructions", () => inspect(
    "Protect a desktop profile",
    "For a new profile, choose Use encrypted workspace during setup. Keep the passphrase safe. It cannot be recovered.\n\nFor an existing profile, save an encrypted backup in Settings. Open an encrypted workspace, then choose Restore as new profile. Check the history before sending. The original files remain readable.\n\nQuit FDB to end the unlocked session. Closing to the tray keeps the workspace open.",
  ));
  if (!globalThis.crypto?.subtle) {
    run.disabled = true;
    feedback.textContent = "Web Crypto is unavailable in this browser. You can still read the desktop instructions.";
  }
}
