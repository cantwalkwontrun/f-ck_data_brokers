"""Authenticated, single-profile state snapshots. Never archive the home directory or vault."""

import json
import os
import uuid
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from PySide6.QtWidgets import QFileDialog, QLineEdit

from fuck_data_brokers import errors, laws, storage

from .protection import derive
from .widgets import button, confirm, dialog, field, label, row, show_issue

# Fixed v1 parameters bound the work requested by an untrusted file.
MAGIC = b'FDB-profile-v1\0'
MAX_BYTES = 64 * 1024 * 1024


def cipher(password: str, salt: bytes) -> AESGCM:
    """Derive a fresh key per archive, independent of any mailbox sign-in."""
    return derive(password, salt)


def seal(state: dict, password: str) -> bytes:
    """Encrypt only the state document. No file paths or arbitrary archive entries."""
    if len(password) < 12:
        raise errors.Oops('Use at least 12 characters.')
    salt, nonce = os.urandom(16), os.urandom(12)
    raw = json.dumps(state, ensure_ascii=False, allow_nan=False).encode()
    if len(raw) > MAX_BYTES - 128:
        raise errors.Oops('Profile too large for a desktop backup.')
    return MAGIC + salt + nonce + cipher(password, salt).encrypt(nonce, raw, MAGIC)


def unseal(blob: bytes, password: str) -> dict:
    """Authenticate before parsing and reject broken references before creating a profile."""
    if not blob.startswith(MAGIC) or not len(MAGIC) + 44 <= len(blob) <= MAX_BYTES:
        raise errors.Oops('Choose an FDB profile backup under 64 MB.')
    payload = blob[len(MAGIC) :]
    try:
        raw = cipher(password, payload[:16]).decrypt(payload[16:28], payload[28:], MAGIC)
        state = json.loads(raw)
        profile = state['profile']
        if (
            not all(isinstance(profile[k], str) and profile[k].strip() for k in ('email', 'name', 'place'))
            or profile['place'] not in laws.PLACES
        ):
            raise ValueError
        if not isinstance(state['brokers'], dict) or not isinstance(state['requests'], dict):
            raise ValueError
        for ref, request in state['requests'].items():
            if ref != request['ref'] or request['broker'] not in state['brokers']:
                raise ValueError
        if not isinstance(state.get('mail', []), list) or not isinstance(state.get('advocacy', {}), dict):
            raise ValueError
        if any(m['ref'] not in state['requests'] for m in state.get('mail', [])):
            raise ValueError
        if any(
            not isinstance(b, dict) or not isinstance(b.get('name'), str) for b in state['brokers'].values()
        ):
            raise ValueError
        # Keep the relay preference so aliases cannot silently switch to direct mail.
        state.pop('advocacy_updates', None)
        return state
    except (InvalidTag, ValueError, KeyError, TypeError, RecursionError) as problem:
        raise errors.Oops('Wrong passphrase or invalid backup. No profile was changed.') from problem


def restore(manager, state):
    """Import into a fresh local account. Never overwrite the current profile."""
    key = uuid.uuid4().hex
    try:
        manager.activate(key)
        with storage.one_at_a_time():
            manager.options['names'][key] = 'Restored ' + key[:8]
            manager.save(write_state=state)
    except Exception:
        manager.restore()
        raise


def transfer(window, importing=False):
    """Keep passwords inside the modal and require explicit confirmation before export."""
    if window.demo:
        return window.demo_notice()
    # An encrypted archive can otherwise quietly become readable files on restore.
    if (
        importing
        and storage.protection is None
        and not confirm(
            window,
            'Restore to readable files?',
            'This workspace is unencrypted. Restoring here writes a readable copy of your personal details and letters. '
            'Choose No and use Settings > Use encrypted workspace to keep the restored profile encrypted. Continue here?',
        )
    ):
        return
    title = 'Restore as new profile' if importing else 'Back up profile'
    chooser = QFileDialog.getOpenFileName if importing else QFileDialog.getSaveFileName
    filename, _ = chooser(window, title, '', 'FDB backup (*.fdb)')
    if not filename:
        return
    path = Path(filename)
    win, box = dialog(window, title)
    box.addWidget(
        label(
            'Only open your own trusted backups. Check sent history before sending anything. Reconnect mailbox and relay services separately.'
            if importing
            else 'Includes personal details, broker requests and advocacy history. Mail settings, passwords and desktop preferences are excluded. Use a new filename and keep the passphrase safe.',
            'sub',
            True,
        )
    )
    password = field(box, 'Backup passphrase', QLineEdit())
    repeat = None if importing else field(box, 'Repeat passphrase', QLineEdit())
    for entry in (password, repeat):
        if entry:
            entry.setEchoMode(QLineEdit.EchoMode.Password)
    issue = label('', 'issue', True)
    issue.hide()
    box.addWidget(issue)

    def apply():
        """Open output exclusively so the backup cannot overwrite a profile or other file."""
        secret = password.text()
        if not secret or (repeat and (len(secret) < 12 or repeat.text() != secret)):
            show_issue(issue, password, 'Enter a matching passphrase with at least 12 characters.')
            return
        try:
            if importing:
                with path.open('rb') as source:
                    data = unseal(source.read(MAX_BYTES + 1), secret)
                restore(window.manager, data)
            else:
                with storage.one_at_a_time():
                    state = storage.load()
                if not state.get('profile'):
                    raise errors.Oops('Set up a profile before making a backup.')
                blob = seal(state, secret)
                with path.open('xb') as out:
                    out.write(blob)
        except (errors.Oops, OSError) as problem:
            show_issue(issue, password, str(problem))
            return
        win.accept()

    box.addLayout(row(None, button('Cancel', win.reject), button(title, apply, True)))
    if win.exec():
        if importing:
            window.reset()
        window.notice.setText(
            'Restored to a new profile. Check for more recent submissions before sending.'
            if importing
            else 'Encrypted backup saved.'
        )
