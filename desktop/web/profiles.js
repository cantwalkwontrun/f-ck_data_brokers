// The header and the profile cards share the avatar renderer.
function avatar(parent, picture) {
  parent.replaceChildren();
  if (picture) {
    const img = element(parent, "img", "");
    img.alt = "";
    img.src = picture;
  } else icon(parent, "Profiles");
}
// Keep only the cropped sample in memory. A cancelled or superseded read
// must never replace a newer choice or change another profile.
function personalise() {
  const editor = $("#identity"),
    name = $("#nickname"),
    file = $("#picture"),
    warning = $("#warning");
  const save = $("#save"),
    remove = $("#remove");
  let picture = user.picture,
    revision = 0;
  function stage(value) {
    revision++;
    picture = value;
    warning.textContent = "";
    save.disabled = false;
    avatar($("#thumbnail"), picture);
    remove.disabled = !picture;
  }
  stage(picture);
  file.value = "";
  name.value = user.label === user.email ? "" : user.label;
  name.placeholder = user.email;
  remove.onclick = () => {
    file.value = "";
    stage("");
  };
  file.onchange = async () => {
    const input = file.files[0];
    if (!input) return;
    const id = ++revision;
    save.disabled = true;
    let bitmap;
    try {
      if (!["image/png", "image/jpeg"].includes(input.type) || input.size > 10 * 1024 * 1024)
        throw Error();
      bitmap = await createImageBitmap(input);
      if (id !== revision) return;
      const { width: w, height: h } = bitmap,
        side = Math.min(w, h);
      if (w * h > 32000000) throw Error();
      const canvas = document.createElement("canvas");
      canvas.width = canvas.height = 160;
      canvas
        .getContext("2d")
        .drawImage(bitmap, (w - side) / 2, (h - side) / 2, side, side, 0, 0, 160, 160);
      stage(canvas.toDataURL());
    } catch {
      if (id === revision) {
        file.value = "";
        save.disabled = false;
        warning.textContent = "Choose a valid PNG or JPEG up to 10 MB and 32 megapixels.";
      }
    } finally {
      bitmap?.close();
    }
  };
  editor.onclose = () => {
    revision++;
    file.value = "";
    $("#thumbnail").replaceChildren();
  };
  $("#cancel").onclick = () => editor.close();
  save.onclick = () => {
    const label = name.value.trim() || user.email;
    if (accounts.some((a) => a !== user && a.label.toLowerCase() === label.toLowerCase())) {
      warning.textContent = "Choose a unique name for this profile.";
      name.focus();
      return;
    }
    Object.assign(user, { label, picture });
    editor.close();
    draw();
  };
  editor.showModal();
}
function profiles() {
  for (const a of accounts) {
    const box = card(),
      line = element(box, "div", "", "row");
    avatar(element(line, "div", "", "portrait"), a.picture);
    const info = element(line, "div", "", "identity");
    element(info, "small", "Profile " + a.number);
    element(info, "h2", a.label, "literal");
    if (a === user) {
      box.classList.add("active-profile");
      element(info, "div", (a.label === a.email ? "" : a.email + " · ") + "California");
      element(line, "span", "Current profile", "tag");
      button(box, "Personalise", personalise, "primary");
    } else button(line, "Switch", () => activate(a)).setAttribute("aria-label", "Switch to " + a.label);
  }
  button(page, "Add sample profile", () => {
    const next = sampleAccount(accounts.length + 1);
    if (accounts.some((a) => a.label.toLowerCase() === next.email))
      next.label = "Profile " + next.number;
    accounts.push(next);
    activate(next);
  });
  element(page, "p", "Sample profiles have separate request histories. Reload to reset the preview.");
}
