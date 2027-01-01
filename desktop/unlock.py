"""Workspace selection is explicit. Never migrate or delete readable files automatically."""

import os

from PySide6.QtWidgets import QLineEdit

from fuck_data_brokers import errors, storage

from .profiles import Profiles
from .protection import MARKER, unlock
from .widgets import button, dialog, field, label, row, show_issue


def choose(base, parent=None):
    """Unlock before loading desktop.json. Only an explicit choice opens the regular home."""
    root = storage.private_folder(base / 'Protected')
    create = not (root / MARKER).exists() and not any(root.iterdir())
    title = 'Create encrypted workspace' if create else 'Unlock encrypted workspace'
    win, box = dialog(parent, title)
    box.addWidget(
        label(
            'Create a separate workspace for all new profiles. Existing files stay where they are. Use a unique passphrase of at least 12 characters. There is no passphrase recovery.'
            if create
            else 'Enter your workspace passphrase. Your mailbox password is separate.',
            'sub',
            True,
        )
    )
    password = field(box, 'Workspace passphrase', QLineEdit())
    repeat = field(box, 'Repeat passphrase', QLineEdit()) if create else None
    for entry in (password, repeat):
        if entry:
            entry.setEchoMode(QLineEdit.EchoMode.Password)
    issue = label('', 'issue', True)
    issue.hide()
    box.addWidget(issue)
    result = None

    def attempt():
        """Never open a different home on authentication failure."""
        nonlocal result
        if repeat and password.text() != repeat.text():
            show_issue(issue, repeat, 'Passphrases do not match.')
            return
        try:
            result = unlock(root, password.text(), create)
        except (errors.Oops, OSError) as problem:
            show_issue(issue, password, str(problem))
            return
        win.accept()

    controls = row(button('Cancel', win.reject), None, button(title, attempt, True))
    if parent is None and not create:
        controls.insertWidget(1, button('Open unencrypted workspace', lambda: win.done(2)))
    box.addLayout(controls)
    if repeat:
        repeat.returnPressed.connect(attempt)
    else:
        password.returnPressed.connect(attempt)
    status = win.exec()
    if status == 2:
        return True
    if not result:
        return False
    os.environ['FDB_HOME'] = str(root)
    storage.protection = result
    return True


def open_protected(window):
    """Switch once per process, discarding all previous profile and view references."""
    if window.demo or storage.protection:
        return
    old = os.environ['FDB_HOME']
    if not choose(window.manager.base, window):
        return
    try:
        manager = Profiles()
        storage.load()
    except Exception:
        os.environ['FDB_HOME'] = old
        storage.protection = None
        raise
    window.attention.arm(0, '')
    window.manager = manager
    window.opts = manager.options
    window.attention.configure()
    window.reset()
    if not window.state.get('profile'):
        window.wizard()
