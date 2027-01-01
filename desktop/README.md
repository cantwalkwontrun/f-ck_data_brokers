# FDB Desktop

For a manual preview, follow the [team test plan](TESTING.md).

## Linux and macOS installation

Extract the source archive. In its top folder, run the following as your
normal user with Python 3.10 or later, venv and an internet connection.

```sh
python3 desktop/install.py
```

The installer creates an isolated environment, downloads binary wheels for
Qt and cryptography and prints the command for a fictional demo. It copies
the app, so you can move the extracted download afterwards.

- **Linux** Open FDB Desktop in your applications menu. On Debian or Ubuntu,
  install python3-venv and the Qt system libraries for your desktop if missing.
  The runtime is in `~/.local/share/fdb-desktop` and the menu entry is
  `~/.local/share/applications/fdb-desktop.desktop`. Both respect XDG_DATA_HOME.
- **macOS** Open `~/Applications/FDB Desktop.app` in Finder. The Python runtime
  lives in `~/Library/Application Support/FDB Desktop`. The launcher is
  unsigned. Keep the Python installation used to create the environment.

To uninstall, turn off start at login, quit the app, then remove only the
launcher and runtime listed above. Keep your separate `~/.fuck_data_brokers`
profile folder and backups. To upgrade, uninstall and run the new installer.
An existing runtime or launcher blocks installation to avoid overwriting it.

## Run from source

From the repository root in a Python virtual environment, run

```sh
python -m pip install -r desktop/requirements.txt
python fdb_desktop.pyw --demo
```

Profiles start with the email address as the display name. Under Profiles,
choose Personalise to change the name or add a PNG or JPEG. Clear the name
to use the email again. The shared local desktop.json holds the names and
160 pixel thumbnails, keyed by profile ID. They are separate from the
identity in request letters. Treat this file as personal data in backups.

The demo uses disposable profiles and blocks CLI commands, external links
and mail. For regular use omit `--demo`. The first profile uses the usual FDB home. For a separate test home, pass
`--home` followed by a private directory outside the checkout. The
`--portable` switch takes precedence and uses `Data` beside the launcher.
Keep this directory private even though Git ignores it. See
[Getting started](Getting%20started.txt) for credentials, updates and backups.

## Protecting records

During desktop setup choose **Use encrypted workspace**, or open it from Settings.
The `--protected` switch opens the same passphrase prompt. Make a separate
encrypted backup before copying an existing profile. Restore it in the protected
workspace and check the history before sending. Cancelling the profile wizard
allows access to Settings for a restore. Keep only one active sending copy.
Existing regular files are unchanged and remain readable. Protect those copies
separately. Neither passphrase can be recovered by the project.

- `protection.py` uses cryptography AES-GCM with random 96-bit nonces. The
  workspace header wraps a random 256-bit key with a scrypt-derived key.
  Format v1 fixes N at 131072, r at 8 and p at 1. Keep `workspace.fdb` and
  the original relative file names together. The file name is authenticated.
- `unlock.py` selects a separate Protected home. `storage.private_output`
  encrypts a memory buffer before writing. Read protected data through
  `storage.read_record`. The worker receives a key through its private input
  channel following a versioned handshake. The regular CLI cannot unlock this
  workspace. Login entries have to be readable by the operating system.
- `backups.py` exports the active state only, including correspondence.
  It excludes desktop preferences, mail configuration and credential stores.
  Import only your own trusted files. Restored profiles have new IDs.
  Review automation, mailbox access, aliases and outstanding requests.
- `attention.py` runs optional reminders against loaded data. The session
  screen hides the workspace between tasks. It pauses in dialogs, leaves
  the workspace key in memory and is independent of file encryption.
  Quit the application to end the session. Closing to the tray keeps it open.
- File names, sizes, timestamps, process memory, system swap, clipboard,
  exported pages and external mail clients are outside file protection.
  An authenticated file format cannot detect restoration of an older valid copy.
  Keep the device, installation and backups under your control. There has
  been no independent security audit.

## Where changes belong

- `workspace.py` owns search, filter handoff and dashboard cohorts. The
  browser equivalent lives in `web/workspace.js` and `web/requests.js`.
  Keep search text in memory and reset it at profile switches.
- `runner.py` asks for confirmation of each final routed message in the
  interactive desktop worker. Browser mail links and the CLI are separate.


- `app.py` owns window lifetime, navigation and the tray. `screens.py`
  renders Overview, Tools, Help and Credits. Keep shared Qt controls in
  `widgets.py`. Font loading and the icon cache live in `theme.py`.
- `colours.py` defines colour roles for both renderers. Change the normal
  palettes and high contrast overrides there. Keep the status labels visible.
  `theme.py` applies them to Qt and `preview.py` writes CSS variables into
  the offline preview. Run the `palette_contrast` test after editing colours.
- `catalogue.py` sets the sidebar order, zoom limits and keyboard defaults.
  The HTML generator exports the shared page and shortcut data. The native
  event handlers stay in `shortcuts.py` and the browser simulations in `web/`.
- `profiles.py` manages the active home and shared desktop preferences.
  FDB's core modules own broker records, requests and letters.
- `brokers.py`, `requests.py`, `representatives.py` and `preferences.py`
  handle their respective pages. `dialogs.py` holds reusable forms.
- `actions.py` derives the Action centre from current records without running
  deadline commands. `privacy.py` summarises local data without reading credentials.
  `diagnostics.py` runs confirmed sign-in checks inside the worker.
- `session.py` owns the child process and prompt display. `runner.py`
  adapts the CLI inside that child. Keep secrets out of command arguments.
- `system.py` handles login startup. `updates.py` checks release assets
  and validates source updates.

## Follow a change through the UI

Start with the relevant page in `app.PAGES`. The page builder runs each time
`Window.go` creates a new page. Parent controls to that page and keep its
signal connections local. Put persistent actions on the window. A restyle
must keep the current page alive so typed searches and selections survive.

For example, to change what happens when someone excludes a broker, follow
`page_brokers.toggle` (a nested callback) to `exclude`, then `Window.mutate`.
The callback collects consent before taking the storage lock. The mutation
checks the displayed snapshot against disk before editing the current state.
The undo point is published after the save succeeds. Use the record key
returned by `chosen` because sorting can change the visible row number.

For a representative letter, follow `representatives.office_detail` to
`advocacy.record`. The original letter snapshot detects concurrent edits.
Reviewing a possible reply, marking a letter answered and saving a reminder
are separate decisions. Keep them separate from the broker send queue.

### Review a profile change

1. Start in `preferences.page_profiles`. The position in the ordered
   `names` mapping supplies the visible number. The profile ID is the key
   for the home, selection and picture. Sorting by display name would
   renumber accounts when someone edits a name.
2. Follow `avatars.edit_identity` to `Profiles.personalise` for display
   changes. The dialog stages edits until Save. `thumbnail` limits the input,
   crops the centre and writes a fresh PNG. `portrait` handles missing or
   invalid pictures. Check both the profile card and the header in
   `Window.update_header_icons` when adjusting spacing.
3. For changes to details used in letters, follow the wizard in `dialogs.py`
   to `Profiles.setup`. Only this path should redraft eligible requests.
   Both paths resolve a blank display name to the email. Existing saved
   names are retained when opening the app.
4. Follow `preferences.switch` through `Profiles.activate`, `save` and
   `Window.reset`. The selected home affects the whole process. Check
   the destination before saving. Preserve the order of the names and
   merge only changed pictures under the registry lock.
5. Try `demo.add_sample_profile` and the corresponding `sampleAccount`
   in `web/state.js`. Each new account starts with empty history. Rebuild
   the HTML with `python -m desktop.preview FDB-Preview.html` in a test
   checkout. Reloading must discard all customisations.

### Find the right regression test

Run `python -m unittest tests.test_desktop -k FILTER` with a substring below.
The full test cases live in [test_desktop.py](../tests/test_desktop.py).

| If you change | Replace `FILTER` with | Check manually too |
| --- | --- | --- |
| Profile name or picture | `profile_display` | Save, switch, restart, then remove the picture and clear the name. |
| Demo accounts | `demo_isolated` | Add two sample profiles and return to Profile 1. |
| Page lifetime or focus | `navigation` | Go back and forward, then activate a control once. |
| Draft removal | `exclusion` | Sort by name, exclude one entry and undo. |
| Representative history | `reopened_letter` | Reopen an answered letter and inspect its dates. |
| Worker input | `prompt` | Cancel a prompt and check that the next operation starts. |
| Key assignment or reading font | `shortcut_recorder` | Change a key, switch profiles and check the Help table. |
| Sidebar or grid spacing | `request_grid` | Check keyboard focus at 200% zoom. |
| Browser export | `browser_preview` | Open the generated HTML offline and reset the demo. |

## Broker artwork

The broker, overview and request tables share `logos.CompanyColumn`. The
desktop reads `icons/brokers.json` locally. A website match is a visual aid,
never proof that a company or recipient address is genuine. Missing logos
use initials. The browser preview uses only fictional names and initials.

For a maintenance refresh, review the public domains in `desktop/refresh_logos.py`
before running `python -m desktop.refresh_logos`. This command sends those
fixed domains to Google's favicon service. Never add a profile export or
user-supplied address to the list. Inspect the pack for placeholders,
obsolete marks and mismatches before packaging. Check redistribution
permissions before a public release. The marks belong to their owners.

## Common changes

1. To **add a page**, put its name in `catalogue.PAGE_KEYS` at the intended
   sidebar position. Use `None` for an unassigned shortcut. Map the name to a
   builder in `app.PAGES` and an offline renderer in `web/navigation.js` (the
   `renderers` object). Build desktop controls into `window.box`. Use
   `window.search_field` to register the search shortcut when applicable.
   Group related buttons in `ActionGrid` in keyboard order. Use a column count
   that divides the group evenly. The grid reduces columns as labels grow.
   Check the sidebar icon, Help and explicit shortcut list. Visit the page twice
   and confirm one click triggers one action.
2. For **a new preference**, decide who owns it. Shared options belong in
   `Profiles.options` and must work when absent from an older desktop.json.
   Use an existing profile's core settings for broker and mail behaviour.
   Test two profiles, a restart and a failed save.
3. For **a record action**, resolve a stable key with `chosen(grid)` before
   opening a dialog. Confirm first, then use `Window.mutate` for local edits
   or a core operation that manages its own lock. Avoid nested locks.
   Use `Window.run` for interactive CLI work. Include cancellation in tests.
4. To **change a prompt**, update `runner.ask` and `Session.consume` together. Test a
   split line, a non-ASCII answer and cancellation. Keep secret values out of
   stdout, errors and test fixtures.

## Checks and Windows packaging

Run `python -m unittest tests.test_desktop` with Qt installed, then
`python -m unittest` for the full suite. The desktop tests skip without Qt.

Repository type checking covers `src`. For a separate desktop audit on
Windows, install basedpyright 1.40.3 in the Qt environment and run
`basedpyright --project desktop/pyrightconfig.json` from the repository root.
The preview workflow runs this check against Python 3.10 with the build
dependencies installed. Ruff checks imports, common Python errors and
PEP 257 docstrings. Keep Qt event names such as `closeEvent` unchanged.

## Fonts and shortcuts

The system font remains the default. Settings can load OpenDyslexic for all
profiles without installing it. The two unmodified OTF files and OFL.txt
come from [OpenDyslexic](https://github.com/antijingoist/opendyslexic/tree/1824da5c0e41dc3e13ffc7f3a636dcaf695d61b7).
Keep the licence with the fonts in both the Windows bundle and offline HTML.

Keep the action IDs in `catalogue.DEFAULTS` stable. Both tables and the
window shortcuts use them. The `shortcuts` preference contains overrides
as portable Qt key strings. An empty string disables one binding. The
`keys` switch disables all bindings without erasing them. The browser tour
tests assignments inside a dedicated field to preserve browser navigation.

## Adding an action icon or credit

Keep symbols in `artwork.PATHS` on the same 24-unit canvas. Map fixed button
labels to symbols in `ACTION_ICONS` and keep the text visible for voice control.
Use `icon=''` for variable labels that could happen to match a command.
The desktop and browser share this catalogue. Check both themes, keyboard
focus and the narrow layout when adding a longer label.

Edit acknowledgements in `credits.CREDITS`. The desktop links are in
`screens.page_credits`. The offline preview displays the acknowledgements
without opening external sites.

## Editing Help

Edit the question and answer pairs in `desktop/faq.py` for both versions.
The first `PREVIEW_COUNT` entries appear before expansion. Search matches all
words across the question and answer. Use the exact desktop control names and
identify steps that are available only in the desktop app. Help is reachable
before setup, so it cannot depend on an active profile or a connected mailbox.

The Qt layout lives in `screens.add_faq`. The offline version uses
`helpGuide` in `web/help.js` and the data exported by `preview.render`. Regenerate
the HTML after edits. Run the desktop tests with `-k help_search` and try
a search that matches a hidden answer in each version.

## Browser tour

With Qt installed, set `PYTHONPATH` to `src` for the command and run
`python -m desktop.preview OUTPUT.html`. The generator reads only the
temporary demo home. It embeds sample fields, icons and the browser simulation
from the following sources.

| Change | Source |
| --- | --- |
| Shell, dialogs and content security policy | `tour.html` |
| Shared colours, including high contrast | `colours.py` |
| Qt styles, font scaling and icon rendering | `theme.py` |
| Browser controls, dimensions and focus | `web/base.css` and `web/controls.js` |
| Language picker and regional formatting | `i18n.py`, `locales.json` and `web/language.js` |
| Sample accounts and current profile | `web/state.js` |
| System theme, manual switch and Dark Reader opt-out | `web/theme.js` and the early meta tags in `tour.html` |
| Page routing, history and persistent listeners | `web/navigation.js` |
| Broker filters, request rows, totals and status colours | `web/requests.js` and `web/requests.css` |
| Profiles, shortcuts, help, tools and advocacy | The corresponding feature files in `web/` |
| Narrow screens | `web/responsive.css` |

The exporter combines these files into one inline JavaScript module and
one stylesheet. This keeps the preview usable from disk without external
imports, a development server or a JavaScript build tool. Add new files to
`STYLES` or `SCRIPTS` in `preview.py`. Keep responsive rules and navigation
initialisation last in their respective lists. Edit the sources and regenerate
the HTML instead of editing the generated copy.

Keep the export allowlist in `preview.py` narrow. Test the
generated file offline before sharing. No deployment is part of the build.

## Windows artifacts

For Windows x64 use Python 3.10, PySide6-Essentials 6.10.3 and PyInstaller
6.22.3. Run `python desktop/package_windows.py OUTPUT` with a dedicated
output directory outside the checkout. This replaces the MSI and ZIP there.
The portable ZIP contains the same application with an extra `portable.flag`.
Check both startup modes and test installation in a disposable Windows account
before distribution.

## Language and region

The globe opens the same picker as Settings. The setup wizard also has a
Language button. System follows the OS display language at launch and
uses OS regional formats. A manual choice applies to every profile on this
device. The browser uses its preferred language and resets on reload.
The privacy jurisdiction and outgoing letters have independent settings.

`i18n.regions()` lists the installed Qt locales. The lookup tries the full
tag, then language and script, then the base language for its default script.
An empty pack means regional formats only. Store IDs and timestamps unchanged.
Keep names, mail, legal text and command arguments out of translation calls.

The initial partial captions were generated offline with M2M100 418M
(jncraton/m2m100_418M-ct2-int8, revision
7c1b2620a4e58dacecbd8bf89cfd6da7eb9eb7b0) and edited for common actions.
Traditional Chinese used OpenCC conversion. These drafts need native review.
Neither tool ships with the app. Reviewers can edit the matching English
keys in `locales.json`, then regenerate the preview and test both renderers.
Keep the English fallback when a translation is uncertain.
