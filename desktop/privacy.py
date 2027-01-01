"""Describe the active profile's local records and outbound data flows."""

from __future__ import annotations

from typing import TYPE_CHECKING

from fuck_data_brokers import errors, mailsettings, records, storage

from .widgets import ActionGrid, button, label, row

if TYPE_CHECKING:
    from .app import Window


def page_privacy(window: Window) -> None:
    """Summarise recorded activity without reading the credential vault or making requests."""
    state = window.state
    profile = state['profile']
    # Show which fields exist without printing their values on the summary screen.
    personal = [
        ('name', 'Name'),
        ('email', 'email'),
        ('email2', 'additional emails'),
        ('city', 'city'),
        ('region', 'state or province'),
        ('country', 'country'),
        ('place', 'privacy region'),
        ('alias_domain', 'alias domain'),
        ('own_domain', 'personal domain'),
    ]
    fields = ', '.join(title for key, title in personal if profile.get(key))
    box = window.section('On this device', 'Profile fields · ' + fields)
    box.addWidget(
        label(
            'Workspace files are encrypted. Keep the passphrase safe. Exports, clipboard contents and existing regular profiles are outside this protection.'
            if storage.protection
            else 'Drafts, request history, reply classifications, letters, reports and backups can contain personal information. They are readable files. Protect the folder and any copies.',
            'sub',
            True,
        )
    )
    if window.demo:
        box.addWidget(label('Temporary fictional profile. Changes reset on normal exit.', '', True))
    else:
        box.addWidget(label(str(storage.home()), '', True))
        box.addWidget(
            ActionGrid(
                button('Open data folder', lambda: window.open_path(storage.home())),
                button('Review profile', window.wizard),
            )
        )

    sent = {r['broker'] for r in state['requests'].values() if r.get('sent_at')}
    letters = list(state.get('advocacy', {}).values())
    box = window.section(
        'Recorded sharing',
        f'{len(sent)} brokers contacted · {len(records.unsent(state))} queued emails · {sum(bool(item.get("sent")) for item in letters)} representative letters marked sent',
    )
    box.addWidget(
        label(
            'Counts reflect local history, not proof of delivery. Inspect the original request for the information included. A follow-up can include additional details.',
            'sub',
            True,
        )
    )
    box.addWidget(
        ActionGrid(
            button('Review requests', lambda: window.go('Requests')),
            button('Review representatives', lambda: window.go('Advocacy')),
        )
    )
    try:
        saved = mailsettings.load(profile)
        provider = {'smtp': 'SMTP / IMAP', 'graph': 'Microsoft Graph', 'gmail': 'Gmail'}.get(
            saved.get('transport', ''), 'No saved mailbox'
        )
        credential = (
            'Saving credentials is disabled.'
            if window.portable
            else 'OS credential storage requested.'
            if saved.get('remember')
            else 'Remember is off.'
        )
    except (errors.Oops, OSError):
        provider, credential = 'Mail settings unavailable.', 'Check this profile in Settings.'
    box = window.section('Mailbox', provider + ' · ' + credential)
    box.addWidget(
        label(
            'Sign-in contacts your mail provider. Inbox checks process matching messages. Full originals remain in your mailbox. Sorting can move messages when enabled.',
            'sub',
            True,
        )
    )
    box.addLayout(row(button('Mailbox settings', lambda: window.go('Settings')), None))
    window.section(
        'External lookups',
        'Broker list and update checks contact external services. Official directories open in your browser without receiving your profile from FDB. You submit representative letters yourself.',
    )
