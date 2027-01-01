"""Plain text help shared by the desktop and the self-contained browser preview."""

# Put the three most common first-run questions first. Search always covers the
# entire list, including answers. Keep these instructions usable without a network.
PREVIEW_COUNT = 3
QUESTIONS = (
    (
        'How do I start without sending anything?',
        'In the desktop app, set up your profile and region. On Overview, choose Guide me through a request. '
        'Pick one broker and review the draft in Requests. You can stop there without connecting a mailbox.',
    ),
    (
        'What can I try in the demo?',
        'The desktop demo and browser preview use fictional profiles. Try preparing a draft, reviewing '
        'a reply or switching profiles. Mail and external tools are disabled. Quit the demo or reload '
        'the browser preview to reset it. Keep real personal details out of both demos.',
    ),
    (
        'How do I see who I contacted?',
        'Open Requests and select a broker, then choose Preview and history. A draft has not been sent. '
        'If you submit it yourself, use Mark sent afterwards. Representative letters have their own history in Advocacy.',
    ),
    (
        'Can I contact a state representative?',
        'In Advocacy, choose Find representatives. Verify the office and its contact instructions, '
        'then review and submit the letter yourself. Use Review letter to update its status. '
        'The broker queue never sends representative letters. An automatic receipt is not an answer.',
    ),
    (
        'What if my region has no verified privacy law?',
        'Choose your actual region. Missing coverage means FDB has not verified the rules. '
        'You can still use New letter in Advocacy to ask an official about privacy protections.',
    ),
    (
        'How do I check replies and reminders?',
        'With a mailbox configured, use Check inbox in Requests. Read the original message in your mail app. '
        'For a manual reply, choose Record reply and paste the text or open a saved email. '
        'Refresh Action centre to review deadlines and reminders.',
    ),
    (
        'How can I undo a broker exclusion?',
        'In Brokers, choose Undo exclusion before editing other records, switching profiles or quitting. '
        'Later you can restore the broker to your list, but you may need to prepare discarded drafts again.',
    ),
    (
        'How do I repeat setup or switch accounts?',
        'Open Profiles and choose Edit profile to repeat setup, or Add profile for another account. '
        'Personalise changes the display name and picture on this device. Leave the name blank to use your email. '
        'Switch to the intended profile before sending. Mailbox settings belong to the profile. '
        'Appearance and keyboard shortcuts are shared.',
    ),
    (
        'Why is my mailbox connection failing?',
        'Confirm the active profile and the account configured in Settings. Choose Test connection to check '
        'sign-in without sending or downloading messages. If it fails, review your provider’s sign-in '
        'instructions. Never share a password, token or sign-in code in a support request.',
    ),
    (
        'How do I protect an existing profile?',
        'Save an encrypted backup in Settings. Choose Use encrypted workspace, set a unique passphrase and restore the backup there as a new profile. '
        'Cancel the new profile wizard to access Settings if needed. Check the history before sending anything. Your original files are still readable. '
        'Quit the desktop app to close the workspace. Keep your passphrase safe. There is no recovery service.',
    ),
    (
        'Where are my data and passwords stored?',
        'In Profiles, choose Open data folder. Installed mode can remember credentials in the operating '
        'system’s credential store. Portable mode keeps records in Data beside the app and does not save '
        'mailbox passwords or refresh tokens. Regular files are readable. Choose Use encrypted workspace during setup or in Settings to keep new records encrypted.',
    ),
    (
        'How do I change text size, contrast or font?',
        'In Settings, adjust Interface zoom or enable High contrast, Larger controls or Use OpenDyslexic font. '
        'Choose Save preferences in the desktop app. The browser preview applies these choices immediately.',
    ),
    (
        'How do I change a keyboard shortcut?',
        'In the desktop shortcut table, select an action and press Enter. Press the new combination and choose '
        'Assign. Escape cancels. Clear removes a binding. In the browser preview, select a shortcut in Settings '
        'and try it in the test field.',
    ),
    (
        'How do I update the desktop app?',
        'Back up your profiles, then choose Check GitHub under Settings. Close FDB before installing. '
        'For a portable update, extract the full ZIP to a new folder and copy your backed-up Data folder '
        'into it. Keep the previous copy until you have checked your records.',
    ),
    (
        'How do I start with Windows or keep FDB in the tray?',
        'In Settings, choose Start with Windows for the installed app. To keep the icon visible, select '
        'Show FDB in the system tray. Choose separately what happens when you minimise or close the window. '
        'Save preferences, then right-click the tray icon to show or quit FDB. Portable mode skips login startup.',
    ),
    (
        'What is the Tools page for?',
        'Tools lists extra FDB commands, including opt-out forms, broker corrections and mailbox sorting. '
        'Search by description or command, select a row and choose Open tool. Check the active profile '
        'and options before continuing. The desktop demo only lets you browse the list.',
    ),
    (
        'What should I include in a bug report?',
        'Include the edition, operating system, steps, expected result and what happened. Use fictional '
        'examples. Remove personal details from screenshots and leave out profile files, letters and credentials.',
    ),
)
