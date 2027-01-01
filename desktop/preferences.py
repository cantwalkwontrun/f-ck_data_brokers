"""Profile selection and computer preferences."""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .app import Window
from PySide6.QtWidgets import QCheckBox, QSpinBox, QSystemTrayIcon

from fuck_data_brokers import laws, roster, storage

from .catalogue import ZOOM_MAX, ZOOM_MIN, ZOOM_STEP
from .i18n import language, language_picker, tr
from .shortcuts import shortcut_table
from .system import PROJECT
from .widgets import (
    ActionGrid,
    button,
    confirm,
    dialog,
    field,
    label,
    panel,
    row,
    select,
)


def page_profiles(window: Window) -> None:
    """List profiles and offer setup or switching for each one."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QVBoxLayout

    from .avatars import ProfilePhoto, edit_identity
    from .demo import add_sample_profile

    active = window.opts['active']
    profile = window.state.get('profile') or {}
    # Keep insertion order stable. Switching accounts changes the highlight,
    # never the number or the association between a photo and a profile ID.
    for number, (key, name) in enumerate(window.opts['names'].items(), 1):
        current = key == active
        frame, box = panel('activeProfile' if current else 'panel')
        frame.setAccessibleName(f'Profile {number}, {name}')
        photo = ProfilePhoto(window.opts.get('pictures', {}).get(key, ''), window.opts['zoom'])
        identity = row(photo)
        identity.setSpacing(14)
        text = QVBoxLayout()
        text.setSpacing(3)
        text.addWidget(label(f'Profile {number}', 'profileNumber'))
        text.addWidget(label(name, 'heading', True))
        if current and profile:
            email = profile.get('email', '')
            region = laws.PLACES[profile['place']][0]
            text.addWidget(
                label('  ·  '.join(v for v in (email if name != email else '', region) if v), 'sub', True)
            )
        identity.addLayout(text, 1)
        if current:
            identity.addWidget(label(tr('Current profile'), 'current'), 0, Qt.AlignmentFlag.AlignVCenter)
        else:
            toggle = button('Switch', lambda k=key: switch(window, k), icon='switch')
            toggle.setAccessibleName(f'Switch to {name}')
            identity.addWidget(toggle)
        box.addLayout(identity)
        if current:
            actions = []
            if profile:
                actions.append(button('Personalise', lambda: edit_identity(window), True, icon='picture'))
            if not window.demo:
                actions.extend(
                    [
                        button('Edit profile' if profile else 'Start setup', window.wizard, not profile),
                        button('Open data folder', lambda: window.open_path(storage.home())),
                    ]
                )
            if len(actions) == 1:
                box.addLayout(row(actions[0], None))
            elif actions:
                box.addWidget(ActionGrid(*actions))
        window.box.addWidget(frame)

    if window.demo:
        window.box.addLayout(
            row(button('Add sample profile', lambda: add_sample_profile(window), icon='plus'), None)
        )
        window.intro('Sample profiles have separate request histories. Changes reset when you quit.')
    else:
        window.box.addLayout(row(button('Add profile', lambda: window.wizard(True)), None))
        window.intro(
            'Each profile has its own broker list, mailbox and request history. Appearance settings are shared.'
        )
    window.box.addStretch()


def switch(window: Window, key: str) -> None:
    """Check the destination home before persisting the active account."""
    old = window.opts['active']
    try:
        window.manager.activate(key)
        storage.load()
        window.manager.save()
    except Exception:
        window.manager.activate(old)
        raise
    window.reset()


def page_settings(window: Window) -> None:
    """Separate shared desktop preferences from per-profile coverage and mail."""
    window.intro(
        'Appearance applies to all profiles. Mail and broker settings are saved separately for each profile.'
    )
    if not window.demo:
        from .unlock import open_protected

        if storage.protection:
            window.section(
                'Encrypted workspace',
                'Profile records, drafts, local reports and preferences are encrypted. Quit FDB to close this workspace. Exports and earlier files outside this workspace are separate.',
            )
        else:
            protection = window.section(
                'Workspace protection',
                'Regular records are readable on disk. Back up this profile first to copy it into a separate encrypted workspace. Existing files will remain readable.',
            )
            protection.addLayout(row(button('Use encrypted workspace', lambda: open_protected(window)), None))
    appearance_section(window)
    from .backups import transfer

    box = window.section(
        'Encrypted backups',
        'Back up this profile or import a trusted backup as a separate account. Your mailbox password stays out of the archive.',
    )
    box.addWidget(
        ActionGrid(
            button('Back up profile', lambda: transfer(window)),
            button('Restore as new profile', lambda: transfer(window, True)),
        )
    )
    reminders_section(window)
    shortcut_table(window, window.section('Keyboard shortcuts'))
    if window.state.get('profile'):
        coverage_section(window)
        mailbox_section(window)
    box = window.section(
        'Updates',
        'Check for your edition on GitHub. Windows downloads open in your browser. Back up your profiles before upgrading.',
    )
    box.addWidget(
        ActionGrid(
            button('Check GitHub', lambda: update_ui(window)),
            button('Releases', lambda: window.open_path(PROJECT + '/releases')),
        )
    )


def appearance_section(window: Window) -> None:
    """Save display and startup options together, independent of profile changes."""
    box = window.section('Appearance and accessibility')
    box.addLayout(
        row(
            button(
                tr('Language and region') + ' · ' + language(), lambda: choose_language(window), icon='globe'
            ),
            None,
        )
    )
    theme = field(box, 'Colour mode', select(['System', 'Light', 'Dark'], window.opts['theme']))
    for index, key in enumerate(('System', 'Light', 'Dark')):
        theme.setItemData(index, key)
        theme.setItemText(index, tr(key))
    theme.setObjectName('theme')
    zoom = zoom_control(box, window.opts['zoom'])
    text_size = QSpinBox()
    text_size.setRange(90, 160)
    text_size.setSingleStep(10)
    text_size.setSuffix('%')
    text_size.setValue(window.opts.get('text_size', 100))
    field(box, 'Text size', text_size)
    controls = preference_controls(window, box)

    def save():
        """Persist shared appearance and startup choices before updating the window."""
        new = {key: w.isChecked() for key, w in controls.items()}
        startup = new.pop('login')
        window.opts.update(new, text_size=text_size.value(), zoom=zoom.value(), theme=theme.currentData())
        window.manager.save(startup=None if window.portable else startup)
        if not window.portable:
            controls['login'].setChecked(window.opts.get('login', False))
        window.restyle()
        window.configure_shortcuts()
        window.notice.setText(tr('Preferences saved.'))

    box.addLayout(row(button('Save preferences', save, True), None))


def zoom_control(box, value: int) -> QSpinBox:
    """Bind the labelled step buttons and spin box to the same zoom range as shortcuts."""
    zoom = QSpinBox()
    zoom.setObjectName('zoom')
    zoom.setRange(ZOOM_MIN, ZOOM_MAX)
    zoom.setSingleStep(ZOOM_STEP)
    zoom.setSuffix('%')
    zoom.setValue(value)
    zoom.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
    zoom.setAccessibleName('Interface zoom')
    caption = label(tr('Interface zoom'))
    caption.setBuddy(zoom)
    box.addWidget(caption)
    smaller = button('−', zoom.stepDown)
    larger = button('+', zoom.stepUp)
    for control, name in ((smaller, 'Decrease zoom'), (larger, 'Increase zoom')):
        control.setAccessibleName(name)
        control.setToolTip(name)
    box.addLayout(row(smaller, zoom, larger, None))
    box.addSpacing(6)
    return zoom


def preference_controls(window: Window, box) -> dict[str, QCheckBox]:
    """Keep saved tray choices when the platform temporarily lacks a notification area."""
    controls = {}
    for key, name in [
        ('simple', 'Simple mode · show secondary actions on demand'),
        ('colour_safe', 'Use purple for resolved requests'),
        ('contrast', 'High contrast'),
        ('large', 'Larger controls'),
        ('dyslexic', 'Use OpenDyslexic font'),
        ('keys', 'Enable keyboard shortcuts'),
        ('login', 'Start with Windows' if sys.platform == 'win32' else 'Start FDB when I sign in'),
        ('tray', 'Show FDB in the system tray'),
        ('minimise_tray', 'Minimise to the system tray'),
        ('close_tray', 'Keep running in the tray when closed'),
    ]:
        if key == 'login':
            box.addSpacing(6)
            box.addWidget(label(tr('Startup and system tray'), 'heading'))
        widget = QCheckBox(tr(name))
        widget.setObjectName(key)
        # Previously enabling the icon always redirected minimise to the tray.
        widget.setChecked(
            window.opts.get(
                key, key in ('simple', 'keys') or (key == 'minimise_tray' and window.opts.get('tray', False))
            )
        )
        controls[key] = widget
        box.addWidget(widget)
    if window.portable:
        controls['login'].setEnabled(False)
        controls['login'].setChecked(False)
        controls['login'].setText(controls['login'].text() + ' (installed only)')
    if not QSystemTrayIcon.isSystemTrayAvailable():
        controls['tray'].setEnabled(False)
    for key in ('minimise_tray', 'close_tray'):
        controls[key].setEnabled(controls['tray'].isEnabled() and controls['tray'].isChecked())
        if controls['tray'].isEnabled():
            controls['tray'].toggled.connect(controls[key].setEnabled)
    box.addWidget(
        label(
            'Right-click the tray icon to show FDB or quit it completely.'
            if controls['tray'].isEnabled()
            else 'No system tray is available. FDB will stay on the taskbar when minimised.',
            'sub',
            True,
        )
    )
    box.addWidget(
        label(
            'Use Tab to move and Space to toggle a setting. See Help for all shortcuts.',
            'sub',
            True,
        )
    )

    return controls


def coverage_section(window: Window) -> None:
    """Apply profile filters only after an explicit review of the draft impact."""
    box = window.section('Profile and coverage')
    box.addWidget(
        ActionGrid(
            button('Edit region', window.wizard),
            button('Manage profiles', lambda: window.go('Profiles')),
            button('Customise list', lambda: window.go('Brokers')),
        )
    )
    rules = (
        ('registered', 'Only brokers on government registries', roster.registered),
        ('business', 'Include providers of work contact details', roster.business),
        ('avoid_apps', 'Exclude social media and app requests', roster.app_policy),
    )
    flags = {}
    for key, title, _ in rules:
        flags[key] = QCheckBox(title)
        flags[key].setChecked(bool(window.state.get(key)))
        box.addWidget(flags[key])

    # Coverage changes may invalidate pending letters. Use the roster operations so
    # draft cleanup matches the CLI and stays separate from appearance preferences.
    def change(state):
        """Apply the selected coverage rules through the core roster operations."""
        for key, _, fn in rules:
            if flags[key].isChecked() != bool(state.get(key)):
                fn(state, flags[key].isChecked())

    def apply_filters():
        """Confirm possible draft removal before changing this profile’s coverage."""
        if confirm(
            window,
            'Apply coverage?',
            'These choices can discard unsent drafts for excluded companies. Continue?',
        ):
            window.mutate(change)

    box.addLayout(row(button('Apply coverage', apply_filters), None))


def mailbox_section(window: Window) -> None:
    """Map the selected account provider to the CLI without handling credentials here."""
    box = window.section(
        'Mailbox',
        'Portable mode asks for credentials each time. Profile data is not encrypted.'
        if window.portable
        else 'Remember uses the operating system’s credential store. Without it, sign in when asked.',
    )

    def test_connection():
        """Require consent for provider sign-in and keep the demo offline."""
        if window.demo:
            window.notice.setText('Demo only. No mailbox is connected and no connection was attempted.')
        elif confirm(
            window,
            'Test saved mailbox?',
            'Sign in to the saved provider for this profile? This may open a browser or refresh a saved sign-in. No message will be sent or downloaded.',
        ):
            window.run('desktop-mail-check')

    # Store the CLI value on the item so reordering or renaming labels is safe.
    provider = field(box, 'Connection', select([]))
    for title, value in (
        ('SMTP and IMAP', 'smtp'),
        ('Gmail', 'gmail'),
        ('Microsoft Graph', 'graph'),
        ('Proton Mail Bridge', 'bridge'),
    ):
        provider.addItem(title, value)
    remember = QCheckBox('Remember on this computer')
    remember.setEnabled(not window.portable)
    box.addWidget(remember)
    box.addWidget(
        ActionGrid(
            button(
                'Configure mailbox',
                lambda: window.run(
                    'setup',
                    '--mail',
                    provider.currentData(),
                    *(['--remember'] if remember.isChecked() else []),
                ),
            ),
            button('Test connection', test_connection),
            button('Mail sorting', lambda: window.launch('sort')),
        )
    )


def update_ui(window: Window) -> None:
    """Choose release lookup for binaries or Git checks for a checkout."""
    if getattr(sys, 'frozen', False):
        window.run('desktop-release', 'portable' if window.portable else 'installed')
    else:
        window.run('desktop-update')


def choose_language(window: Window, parent=None) -> bool:
    """Share one picker across the header, setup and Settings. Cancel leaves everything intact."""
    win, box = dialog(parent or window, tr('Language and region'))
    saved = window.opts.get('language', 'system')
    picker = field(box, 'Language / ' + tr('Search'), language_picker(saved))
    box.addWidget(
        label(
            'Translations are partial and machine-generated. Missing text stays in English. Letters are unchanged.',
            'sub',
            True,
        )
    )

    def apply():
        """Ignore incomplete searches so typing cannot save a stale combo index."""
        index = picker.findText(picker.currentText())
        if index < 0:
            picker.setFocus()
            picker.showPopup()
            return
        tag = picker.itemData(index)
        window.opts['language'] = tag
        window.manager.save()
        win.accept()

    box.addLayout(
        row(
            button('System', lambda: picker.setCurrentText(picker.itemText(0))),
            button('English', lambda: picker.setCurrentText(picker.itemText(1))),
            None,
            button('Cancel', win.reject),
            button('Save', apply, True),
        )
    )
    picker.setFocus()
    if editor := picker.lineEdit():
        editor.selectAll()
    if win.exec():
        window.rebuild()
        window.globe.setFocus()
        return True
    return False


def reminders_section(window: Window):
    """Keep session secrets separate from persisted reminder choices."""
    from PySide6.QtWidgets import QLineEdit

    from .widgets import show_issue

    box = window.section(
        'Reminders and privacy',
        'While FDB runs, check loaded records for urgent items. Turn on the tray icon for desktop notifications. Refresh after using another app.',
    )
    minutes = QSpinBox()
    minutes.setRange(0, 1440)
    minutes.setSuffix(' min')
    minutes.setSpecialValueText('Off')
    minutes.setValue(window.opts.get('reminders', 0))
    minutes.setDisabled(window.demo)
    field(box, 'Check Action centre every', minutes)

    def save():
        """Do not change unrelated appearance or startup options."""
        window.opts['reminders'] = minutes.value()
        window.manager.save()
        window.attention.configure()
        window.notice.setText('Reminder preferences saved.')

    box.addLayout(row(button('Save reminders', save), None))
    box.addWidget(
        label(
            'The session screen hides the workspace between tasks. It pauses during dialogs and ends when FDB exits. Local files remain readable. Use your operating system lock for device protection.',
            'sub',
            True,
        )
    )
    delay = QSpinBox()
    delay.setRange(0, 240)
    delay.setSuffix(' min')
    delay.setSpecialValueText('Off')
    if window.attention.verifier:
        delay.setValue(window.attention.idle.interval() // 60000)
    field(box, 'Hide after inactivity this session', delay)
    secret = field(box, 'New session passphrase', QLineEdit())
    secret.setEchoMode(QLineEdit.EchoMode.Password)
    issue = label('', 'issue', True)
    issue.hide()
    box.addWidget(issue)

    def arm():
        """Discard the plain input immediately after arming."""
        if delay.value() and len(secret.text()) < 8:
            show_issue(issue, secret, 'Enter at least 8 characters.')
            return
        window.attention.arm(delay.value(), secret.text())
        secret.clear()
        issue.hide()
        window.notice.setText('Session screen enabled.' if delay.value() else 'Session screen off.')

    box.addLayout(row(button('Apply session screen', arm), None))
