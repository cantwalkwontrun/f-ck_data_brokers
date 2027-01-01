# FDB Desktop team preview

## Browser team checklist

Open **Help > Team checklist**, or search for **Team checklist**. Try the
six checks with fictional records. Return to Help after each check. Mark
an issue only if you observed one and use Skipped for unavailable equipment.
For speech, start your usual screen reader before testing. For translations,
choose a language you read fluently and flag ambiguous actions.

Select **Review results** and check the text before using **Copy results**.
If clipboard access is unavailable, use the system Copy command on the
selected report. Share it privately with the browser version, language
tested and steps to reproduce any issue. The report has no automatic
submission. A reload or Reset demo clears the checklist.

## Browser encryption exercise

From Overview, choose **Try encryption**, **Encrypt sample**, then **Restore
sample**. Check that the original fictional record returns. Repeat and check
that the encrypted text changes. The exercise uses a temporary browser key.
It cannot open desktop backups or verify desktop passphrase handling.

## Security and navigation checks

Use an isolated test folder and fictional records. Never use your regular
mailbox or send a real request for this test.

1. In the desktop setup wizard choose Use encrypted workspace. Create a
   temporary passphrase, add a sample profile, prepare a draft and quit.
   Verify the regular workspace did not receive the new profile.
2. Try a wrong passphrase, then the correct one. Check the draft and make
   a separate encrypted backup. Restore as a new profile. Check history,
   switch back and confirm the source profile is unchanged.
3. Decline the readable HTML export. Confirm no readable copy is created.
   Check the inactivity screen and quit with the tray enabled.
4. In both demos click all three totals. Search by company or office, use
   the sidebar toggle, and switch profiles. Check the visible counts.
5. Test keyboard navigation, Narrator, NVDA or VoiceOver where available.
   Report the platform, page, locale and exact steps. Do not attach private
   records, session passphrases, backup files or real mailbox screenshots.

## Language checks

Use the globe beside the theme button. Search for es-ES, save and check
the request status filter. Try ar-EG and check the reading direction.
Switch back to English using the globe, then select System. Report any
incorrect text with the region code, screen and suggested wording.

During desktop setup, enter fictional details and change Language before
continuing. Verify the fields are intact. In a temporary desktop profile
restart to check persistence. Browser changes reset on reload. Check that
an existing letter and the privacy jurisdiction stay unchanged throughout.

## Quick preview

In Profiles, choose Personalise and enter a display name. Use a sample PNG or
JPEG. Check the header and current profile after saving. Try removing the
picture and cancelling. Clear the name and save to restore the email address.


Open FDB-Preview.html in a browser. Select an awaiting reply, simulate a
response and check that the resolved count increases. Open Profiles, choose Add sample profile and
check that its request list is empty. Try the advocacy letter and reset the
demo. This is a browser simulation. It cannot exercise Qt or real email.

To test the native interface, extract the entire Windows ZIP and launch
**FDB Demo.exe**. Confirm the window says Demo. Check a sent request with
Record reply, switch profiles and open the sample advocacy letter. Quit and
reopen to check that the sample history resets. Demo mode blocks profile
editing, worker commands and external links. Never enter personal data.

In **Help**, search for **refresh tokens**. Confirm the answer about password
storage appears. Clear the search, expand the list and search for a word that
does not occur. Clear it again and check that the full list returns.

## First-run and persistence checks

Use **FDB Desktop.exe** only for the following checks. These use the real
application with an empty portable home. Start with the portable Windows x64 ZIP. Allow about 15 minutes. Use a fresh,
private, writable folder on a disposable account or VM with networking off.
The build is unsigned. Use a trusted team copy and compare its SHA-256 with
the digest provided by the organiser. Stop if Windows blocks the build and
report the warning. Leave operating system protections enabled.

Extract the entire ZIP, check that portable.flag is beside FDB Desktop.exe
and launch it. Stop if the main window title behind the wizard lacks Portable or if you see existing records.
The installed edition can share the normal CLI home. Keep MSI testing on a
separate clean VM.

Use invented data only. Leave mail unconfigured and skip sending, inbox
checks, external lookups, registry refreshes, updates and login startup.
The application can perform real actions. Offline testing is a precaution.

## First pass for everyone

Record Pass, Fail, Blocked or Skipped for each ID. Note what actually happened.

| ID | Try this | Expected result |
| --- | --- | --- |
| A | Leave the profile name blank and enter Avery Exampleton, avery@example.com, USA, California and Sampleville. Reopen Edit profile, change the name and cancel. | The original identity remains. |
| B | Sort Brokers, select a row, then filter until that broker disappears. Click Details. Clear the filter and select a visible company with an email route. | A hidden selection cannot open another company. Details matches the visible selection. |
| C | Prepare a draft for that broker. Inspect Preview and history in Requests. | The company and identity match. The draft remains unsent. |
| D | In Advocacy choose New letter. Use Representative Example as the office. Save a draft and close the preview. | The letter appears in Advocacy only. The broker queue has no new request. |
| E | Add a second profile with River Exampleton, river@example.com and the same region. Check both lists. Switch back to Profile 1. | The second profile has no first-profile requests or letters. Both drafts return in Profile 1. |
| F | On Brokers, search and select a row. Toggle the theme and use Ctrl++ to zoom. Open Requests and Settings, then navigate back and forward repeatedly. | Appearance changes preserve the current search and selection. Each history action moves one step. |
| G | Check Settings, quit and reopen. | Remember and login startup are unavailable in portable mode. Drafts and saved appearance persist. |

## Additional demo checks

- In Overview, choose Guide me through a request. Cancel at the destination
  check, then try again and prepare one draft. Check the recipient and status.
- Exclude that company in Brokers and immediately choose Undo exclusion.
  Confirm that the draft returns. Changing another record ends the undo window.
- In Action centre, open the representative draft and mark it sent in demo
  only. Reopen it, set a 30-day reminder and check the date in Action centre.
  Record a sample reply for a sent broker. Confirm that the two histories differ.
- Check the Privacy summary and switch profiles. Counts must follow the
  selected person. In demo, Settings > Test connection must stay offline.

## Divide the second pass

- In **Requests**, resize the window and zoom from 100% to 200% and back.
  Check that buttons align, labels fit and the active sidebar row meets the page.
- On Overview, compare draft, contacted and resolved totals with their table
  labels in light and dark mode. Select a row and switch themes. The text
  should stay legible and the same request should remain selected. Enable
  high contrast and confirm the labels still convey each status.
- Check **keyboard access** with Tab, Shift+Tab, Space, Ctrl+F and F1. Try high contrast,
  200% zoom and a screen reader or voice control. Record the control name and
  any unreachable action. Disable shortcuts, save, check F1 and re-enable.
- Enable **Use OpenDyslexic font**, save and reopen the app. Check text in
  navigation, tables and dialogs at different zoom levels. Switch it off and
  check the original typeface returns. No font installation should be needed.
- In **Keyboard shortcuts**, select Back, press Enter and try F1. Check the
  warning names the existing action. Assign Ctrl+Shift+K, open Help and use
  the new shortcut to return. Check persistence outside demo mode. Try Clear,
  Escape and Use default. Only test Restore all defaults in a temporary profile
  directory because shortcuts are shared. In the browser, use Test a shortcut.
- With Windows Narrator, verify that the selected navigation item, empty
  request dates, key conflicts and setup errors are announced clearly.
- Test the **window lifecycle**. Cancel setup repeatedly, close the wizard before its parent,
  try closing the parent while the wizard is open, then reopen. Record any
  remaining process after quitting. Enable Show FDB in the system tray.
  With both tray behaviours off, minimise to the taskbar. Then try minimise
  and close to the tray separately. Restore with Show FDB and exit with Quit FDB.
- In a disposable Windows account, enable Start with Windows in the installed
  edition, save and sign in again. Check that one FDB window opens with the
  expected profile. Disable startup, save and repeat before uninstalling.
- In Credits, verify the project and font credits. In the demo, check that
  external links and Open tool are disabled.
- Open the saved letter from Advocacy. Verify the office and status match
  the draft. A possible reply must not mark it answered.
- In a clean Windows VM snapshot, test the **installer**. Install the MSI as an ordinary
  user. Check the Start shortcut, first run and restart. Use fake data. Exit,
  uninstall and check that the app is removed and personal data retained.
  Restore the snapshot after recording results.

## Send feedback privately

Copy the lines below into the team's review thread. Use one report per issue.

    Build filename and SHA-256
    Windows version, display scaling and assistive technology
    Test ID and result
    Steps to reproduce
    Expected result
    Actual result and frequency
    Severity and workaround, if any

Stop testing and notify the organiser privately for a wrong recipient,
cross-profile data, unexpected sending, saved portable credentials or data loss.
Never attach the Data folder, original emails, tokens, raw logs or unredacted
screenshots. Delete the disposable extraction after closing the application.
