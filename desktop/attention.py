"""Window-owned timers for private reminders and an optional session screen."""

import hashlib
import hmac
import os

from PySide6.QtCore import QEvent, QObject, QTimer
from PySide6.QtWidgets import QApplication, QDialog, QLineEdit, QVBoxLayout

from .actions import pending
from .widgets import button, field, label, row, show_issue


class Attention(QObject):
    """Keep one pair of timers per window. Both are inactive by default."""

    def __init__(self, window):
        """Attach once so rebuilding a page cannot duplicate background work."""
        super().__init__(window)
        self.window = window
        self.last = None
        self.reminder = QTimer(self)
        self.reminder.timeout.connect(self.check)
        self.idle = QTimer(self)
        self.idle.setSingleShot(True)
        self.idle.timeout.connect(self.lock)
        self.locked = False
        self.salt = os.urandom(16)
        self.verifier = b''
        self.configure()

    def configure(self):
        """Only notify for a new set of urgent items while the app is running."""
        self.reminder.stop()
        minutes = self.window.opts.get('reminders', 0)
        if minutes and not self.window.demo:
            self.reminder.start(minutes * 60000)

    def check(self):
        """Keep names, counts, email addresses and message contents off the lock screen."""
        if self.locked or QApplication.activeModalWidget():
            return
        urgent = tuple((a.kind, a.ref, a.reason) for a in pending(self.window.state) if a.priority <= 1)
        identity = (self.window.opts['active'], urgent)
        if urgent and identity != self.last:
            text = 'Open Action centre to review pending items.'
            self.window.notice.setText(text)
            if self.window.tray_available():
                self.window.tray.showMessage('FDB Desktop', text)
        self.last = identity

    def eventFilter(self, watched, event):
        """Observe activity only. Never store input events or their contents."""
        if not self.locked and event.type() in (
            QEvent.Type.KeyPress,
            QEvent.Type.MouseButtonPress,
            QEvent.Type.Wheel,
            QEvent.Type.TouchBegin,
        ):
            self.idle.start()
        return False

    def digest(self, password):
        """Keep only a salted verifier for the lifetime of this session."""
        return hashlib.scrypt(password.encode(), salt=self.salt, n=16384, r=8, p=1, dklen=32)

    def arm(self, minutes, password):
        """Arm or disable the session screen independently of operating system credentials."""
        app = QApplication.instance()
        if app:
            app.removeEventFilter(self)
        self.idle.stop()
        self.verifier = b''
        if minutes and app:
            self.verifier = self.digest(password)
            self.idle.start(minutes * 60000)
            app.installEventFilter(self)

    def lock(self):
        """Conceal the workspace between tasks. Never interrupt a modal operation."""
        if not self.verifier or self.locked:
            return
        if QApplication.activeModalWidget() or QApplication.activePopupWidget():
            self.idle.start()
            return
        self.locked = True
        central = self.window.centralWidget()
        # An idle session must not expose a profile through a navigation shortcut.
        for binding in self.window.shortcuts:
            binding.setEnabled(False)
        central.hide()
        title = self.window.windowTitle()
        self.window.setWindowTitle('FDB Desktop')
        win = QDialog(self.window)
        win.setWindowTitle('Unlock FDB')
        box = QVBoxLayout(win)
        entry = field(box, 'Session passphrase', QLineEdit())
        entry.setEchoMode(QLineEdit.EchoMode.Password)
        issue = label('', 'issue', True)
        issue.hide()
        box.addWidget(issue)

        def unlock():
            """Keep the workspace hidden following a failed attempt."""
            if hmac.compare_digest(self.digest(entry.text()), self.verifier):
                win.accept()
            else:
                entry.clear()
                show_issue(issue, entry, 'Incorrect session passphrase.')

        box.addLayout(row(button('Quit', win.reject), None, button('Unlock', unlock, True)))
        entry.returnPressed.connect(unlock)
        if win.exec():
            self.window.setWindowTitle(title)
            central.show()
            self.window.configure_shortcuts()
            self.locked = False
            self.idle.start()
        else:
            self.window.closing = True
            self.window.close()
            QApplication.quit()
        win.deleteLater()
