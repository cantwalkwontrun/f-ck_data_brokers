"""FDB Desktop. All mutations use the same storage lock as the CLI."""

from __future__ import annotations

import os
import sys
from contextlib import nullcontext
from pathlib import Path
from typing import Callable, TypeVar

from PySide6.QtCore import QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QScrollArea,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from fuck_data_brokers import errors, storage
from fuck_data_brokers.shapes import State

from . import actions, brokers, preferences, privacy, representatives, requests, screens
from .catalogue import PAGE_KEYS, ZOOM_MAX, ZOOM_MIN
from .demo import sandbox
from .dialogs import Wizard, options
from .i18n import configure_language, tr
from .profiles import Profiles
from .session import Session
from .system import ROOT
from .theme import appearance, brand, glyph, labelled_icon_size, symbol_colour
from .widgets import ActivityNotice, button, confirm, label, panel, row, size_table_rows

Result = TypeVar('Result')

# Page renderers stay in Qt. The sidebar and browser use the order in catalogue.PAGE_KEYS.
PAGES = {
    'Overview': screens.page_overview,
    'Brokers': brokers.page_brokers,
    'Action centre': actions.page_actions,
    'Requests': requests.page_requests,
    'Advocacy': representatives.page_advocacy,
    'Profiles': preferences.page_profiles,
    'Tools': screens.page_tools,
    'Privacy': privacy.page_privacy,
    'Settings': preferences.page_settings,
    'Help': screens.page_help,
    'Credits': screens.page_credits,
}


class Window(QMainWindow):
    """Own the active profile, current page and navigation history."""

    search: QLineEdit | None

    def __init__(self, portable: bool = False, *, demo: bool = False) -> None:
        """Attach the profile manager and schedule setup for an empty home."""
        super().__init__()
        self.demo = demo
        self.portable = portable or demo
        self.undo_exclusion: brokers.Exclusion | None = None
        self.filters: dict[str, tuple] = {}
        self.sorts: dict[str, tuple] = {}
        self.manager = Profiles()
        self.opts = self.manager.options
        self.history = []
        self.index = -1
        self.tray = QSystemTrayIcon(self)
        self.tray.setToolTip('FDB Desktop')
        self.tray_menu = QMenu(self)
        self.tray_menu.addAction('Show FDB', self.restore)
        self.tray_menu.addAction('Quit FDB', self.quit)
        self.tray.setContextMenu(self.tray_menu)
        self.tray.activated.connect(
            lambda reason: (
                self.restore()
                if reason
                in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick)
                else None
            )
        )
        self.setWindowTitle('FDB Desktop' + ('   /   Portable' if portable else ''))
        self.resize(1150, 770)
        if isinstance(geometry := self.opts.get('geometry'), str) and geometry:
            from PySide6.QtCore import QByteArray

            self.restoreGeometry(QByteArray.fromBase64(geometry.encode()))
        self.setMinimumSize(720, 510)
        self.state = storage.load()
        self.shortcuts = []
        self.closing = False
        self.rebuild()
        from .attention import Attention

        self.attention = Attention(self)
        QApplication.styleHints().colorSchemeChanged.connect(self.scheme_changed)
        if not self.state.get('profile'):
            QTimer.singleShot(0, self.wizard)

    def rebuild(self) -> None:
        """Recreate the window shell after a profile change."""
        configure_language(self.opts.get('language', 'system'))
        self.dark, ink = appearance(self.opts)
        root = QWidget()
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.make_sidebar(layout, ink)
        self.make_header(layout, ink)
        self.configure_tray()
        self.configure_shortcuts()
        self.go(self.history[self.index] if self.history else 'Overview', False)

    def rail_width(self) -> int:
        """Allow wider glyphs and the outer scrollbar without cutting off labels."""
        base = round(206 * min(1.4, self.opts['zoom'] / 100))
        from PySide6.QtGui import QFontMetrics

        font = self.font()
        font.setBold(True)
        metrics = QFontMetrics(font)
        # Include the icon, its gap, button padding and the vertical scrollbar.
        return max(
            base,
            max(metrics.horizontalAdvance(btn.text()) for btn in self.nav.values())
            + 55
            + labelled_icon_size(max(20, round(20 * self.opts['zoom'] / 100))).width(),
        )

    def make_sidebar(self, layout, ink):
        """Build navigation in the shared sidebar order."""
        sidebar = QWidget()
        sidebar.setObjectName('rail')
        nav = QVBoxLayout(sidebar)
        nav.setContentsMargins(0, 0, 0, 14)
        nav.setSpacing(0)
        self.nav = {}
        for name in PAGE_KEYS:
            btn = button(name, lambda dest=name: self.go(dest), icon='')
            btn.setObjectName('nav')
            btn.setCheckable(True)
            btn.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            btn.setIcon(glyph(name, symbol_colour(name), labelled=True))
            nav.addWidget(btn)
            if name == 'Advocacy':
                # Fit the inset rule inside the original 14 px gap so the
                # selected page still meets the canvas along its full edge.
                divider = QWidget()
                divider.setObjectName('navDivider')
                divider.setFixedHeight(14)
                nav.addWidget(divider)
            self.nav[name] = btn
        nav.addStretch()
        mode = label('DEMO' if self.demo else 'PORTABLE' if self.portable else 'DESKTOP', 'tag')
        mode.setContentsMargins(20, 0, 0, 0)
        nav.addWidget(mode)
        self.rail = rail = QScrollArea()
        rail.setAccessibleName(tr('Main navigation'))
        rail.setWidgetResizable(True)
        # Keep the selected row flush with the page even when zoom requires scrolling.
        rail.setLayoutDirection(
            Qt.LayoutDirection.LeftToRight if self.isRightToLeft() else Qt.LayoutDirection.RightToLeft
        )
        rail.setWidget(sidebar)
        sidebar.setLayoutDirection(self.layoutDirection())
        rail.setFixedWidth(self.rail_width())
        layout.addWidget(rail)

    def make_header(self, layout, ink):
        """Create history controls and the scrollable page host."""
        main = QVBoxLayout()
        main.setContentsMargins(24, 8, 24, 14)
        main.setSpacing(12)
        layout.addLayout(main, 1)
        self.back = button('', lambda: self.travel(-1))
        self.forward = button('', lambda: self.travel(1))
        for b, title in [(self.back, 'Back'), (self.forward, 'Forward')]:
            b.setObjectName('icon')
            b.setIconSize(QSize(20, 20))
            b.setIcon(glyph(self.history_icon(title), ink))
            b.setAccessibleName(tr(title))
            b.setToolTip(tr(title))
        full = self.opts['names'][self.opts['active']]
        self.account = button('', lambda: self.go('Profiles'), icon='')
        self.account.setAccessibleName('Manage profile ' + full)
        self.account.setToolTip(full)
        self.collapse = button('', self.toggle_sidebar)
        self.find_button = button('', self.find_anything)
        for control, title in [(self.collapse, 'Toggle sidebar'), (self.find_button, 'Search everywhere')]:
            control.setObjectName('icon')
            control.setAccessibleName(title)
            control.setToolTip(title)
        self.rail.setVisible(not self.opts.get('collapsed', False))
        self.globe = button('', lambda: preferences.choose_language(self))
        self.globe.setObjectName('icon')
        self.globe.setAccessibleName(tr('Language and region'))
        self.globe.setToolTip(tr('Language and region'))
        self.mode = button('', self.toggle_theme)
        self.mode.setObjectName('icon')
        self.update_header_icons(ink)
        main.addLayout(
            row(
                self.back,
                self.forward,
                self.collapse,
                None,
                self.find_button,
                self.globe,
                self.mode,
                self.account,
            )
        )
        self.viewport_area = QScrollArea()
        self.viewport_area.setWidgetResizable(True)
        main.addWidget(self.viewport_area, 1)
        self.notice = ActivityNotice()
        if self.demo:
            main.addWidget(
                label(
                    'Demo data resets on exit. Mail, external links and tools are disabled.',
                    'tag',
                    True,
                )
            )
        main.addWidget(self.notice)

    def history_icon(self, name: str) -> str:
        """Point Back towards the reading start edge in either direction."""
        if self.isRightToLeft():
            return {'Back': 'Forward', 'Forward': 'Back'}.get(name, name)
        return name

    def update_header_icons(self, ink: str) -> None:
        """Name the action offered by the theme switch for speech and keyboard users."""
        name = 'Light mode' if self.dark else 'Dark mode'
        self.mode.setAccessibleName(tr(name))
        self.mode.setToolTip('Switch to ' + name.lower())
        self.mode.setIcon(glyph(name, ink))
        self.globe.setIcon(glyph('globe', ink))
        self.find_button.setIcon(glyph('search', ink))
        self.collapse.setIcon(glyph('sidebar', ink))
        size = max(20, round(20 * self.opts['zoom'] / 100))
        for control in (self.mode, self.globe, self.collapse, self.find_button, self.back, self.forward):
            control.setIconSize(QSize(size, size))
        for control in (self.account, *self.nav.values()):
            control.setIconSize(labelled_icon_size(size))
        from PySide6.QtGui import QIcon

        from .avatars import portrait

        active = self.opts['active']
        name = self.opts['names'][active]
        # Keep both ends of a long address visible. Assistive technology and
        # the tooltip receive the complete name when the header is built.
        display = self.account.fontMetrics().elidedText(name, Qt.TextElideMode.ElideMiddle, 200)
        self.account.setText(display.replace('&', '&&'))
        picture = portrait(self.opts.get('pictures', {}).get(active, ''), header=True)
        self.account.setIcon(
            QIcon(picture) if not picture.isNull() else glyph('Profiles', ink, labelled=True)
        )

    def configure_tray(self) -> None:
        """Synchronise the notification icon only on appearance or tray changes."""
        self.tray.setIcon(brand(self.dark, True))
        self.tray.setVisible(self.opts.get('tray', False) and QSystemTrayIcon.isSystemTrayAvailable())

    def configure_shortcuts(self) -> None:
        """Replace key bindings without reloading icons or changing tray visibility."""
        # Qt defers deletion until control returns to the event loop. Disable old bindings now
        # so a rapid second keypress only triggers the replacement.
        for shortcut in self.shortcuts:
            shortcut.setEnabled(False)
            shortcut.deleteLater()
        self.shortcuts = []
        if self.opts.get('keys', True):
            from .shortcuts import commands

            for keys, action in commands(self):
                shortcut = QShortcut(QKeySequence(keys), self)
                shortcut.activated.connect(action)
                self.shortcuts.append(shortcut)

    def search_field(self, name: str, hint: str) -> QLineEdit:
        """Register the active page's labelled input as the search shortcut target."""
        self.search = QLineEdit()
        self.search.setAccessibleName(tr(name))
        self.search.setPlaceholderText(tr(hint))
        return self.search

    def find_anything(self):
        """Open an account-scoped command palette."""
        from .workspace import palette

        palette(self)

    def toggle_sidebar(self):
        """Keep the navigation toggle reachable even with the rail hidden."""
        self.opts['collapsed'] = not self.rail.isHidden()
        self.manager.save()
        self.rail.setVisible(not self.opts['collapsed'])
        self.go(self.history[self.index], False)

    def focus_search(self) -> None:
        """Select the search field on pages that provide one."""
        if self.search:
            self.search.setFocus()
            self.search.selectAll()

    def zoom(self, delta: int) -> None:
        """Persist a bounded percentage change and resize the current page."""
        value = min(ZOOM_MAX, max(ZOOM_MIN, self.opts['zoom'] + delta))
        if value == self.opts['zoom']:
            return
        self.opts['zoom'] = value
        self.manager.save()
        self.restyle()

    def toggle_theme(self) -> None:
        """Switch directly between light and dark modes."""
        self.opts['theme'] = 'Light' if self.dark else 'Dark'
        self.manager.save()
        self.restyle()

    def scheme_changed(self, scheme):
        """Follow OS colour changes only in System mode."""
        if self.opts['theme'] == 'System':
            self.restyle()

    # Update the current widgets in place. Rebuilding this page would discard unsaved form
    # entries, search text and selection.
    def restyle(self) -> None:
        """Apply appearance changes without replacing active page controls."""
        from PySide6.QtWidgets import QComboBox, QSpinBox, QTableWidget

        self.dark, ink = appearance(self.opts)
        self.configure_tray()
        self.rail.setFixedWidth(self.rail_width())
        for key, control in {**self.nav, 'Back': self.back, 'Forward': self.forward}.items():
            control.setIcon(glyph(self.history_icon(key), symbol_colour(key), labelled=key in self.nav))
        self.update_header_icons(ink)
        from .avatars import ProfilePhoto

        for photo in self.viewport_area.findChildren(ProfilePhoto):
            photo.refresh(self.opts['zoom'])
        for grid in self.viewport_area.findChildren(QTableWidget):
            size_table_rows(grid)
        zoom = self.viewport_area.findChild(QSpinBox, 'zoom')
        if zoom:
            zoom.setValue(self.opts['zoom'])
        theme = self.viewport_area.findChild(QComboBox, 'theme')
        if theme:
            theme.setCurrentIndex(theme.findData(self.opts['theme']))

    def intro(self, text: str) -> None:
        """Add explanatory text to the active page."""
        self.box.addWidget(label(tr(text), 'sub', True))

    def section(self, title: str, text: str = '') -> QVBoxLayout:
        """Create a titled panel and return its content layout."""
        frame, box = panel()
        box.addWidget(label(tr(title), 'heading', True))
        if text:
            box.addWidget(label(tr(text), 'sub', True))
        self.box.addWidget(frame)
        return box

    def demo_notice(self) -> None:
        """Explain why an external action is unavailable."""
        self.notice.setText('Unavailable in demo mode. Use the sample records instead.')

    def launch(self, command: str) -> None:
        """Collect CLI options and route saved replies to the local editor."""
        if self.demo:
            return self.demo_notice()
        args = options(self, command)
        if command == 'reply' and args and len(args) < 3:
            from pathlib import Path

            if len(args) == 2 and Path(args[1]).is_file():
                return self.run(*args)
            if len(args) == 2 and args[1] in self.state['requests']:
                return requests.record_reply(self, args[1])
            raise errors.Oops('Choose a request in Requests and use Record reply, or provide a file.')
        self.run(*args)

    def travel(self, delta: int) -> None:
        """Move through existing history without pushing another entry."""
        if 0 <= self.index + delta < len(self.history):
            self.index += delta
            self.go(self.history[self.index], False)

    def go(self, dest: str, push: bool = True) -> None:
        """Render a destination and discard obsolete forward history on new visits."""
        if not self.state.get('profile') and dest not in ('Profiles', 'Help', 'Settings', 'Credits'):
            dest = 'Profiles'
        if not self.history or (push and dest != self.history[self.index]):
            self.history = self.history[: self.index + 1] + [dest]
            self.index += 1
        for name, btn in self.nav.items():
            btn.setChecked(name == dest)
        self.back.setEnabled(self.index > 0)
        self.forward.setEnabled(self.index < len(self.history) - 1)
        self.search = None
        self.notice.setText('' if self.demo else 'Local records · ' + self.opts['names'][self.opts['active']])
        page = QWidget()
        page.setObjectName('canvas')
        self.box = QVBoxLayout(page)
        self.box.setContentsMargins(0, 2, 0, 2)
        self.box.setSpacing(12)
        page.setAccessibleName(tr(dest))
        self.viewport_area.setAccessibleName(tr(dest))
        if self.rail.isHidden():
            self.box.addWidget(label(tr(dest), 'heading'))
        PAGES[dest](self)
        # A button on the old page may still be handling the click that brought us here. Detach
        # it now and let Qt destroy it after the handler returns.
        previous = self.viewport_area.takeWidget()
        if previous is not None:
            previous.hide()
            previous.deleteLater()
        self.viewport_area.setWidget(page)
        self.viewport_area.verticalScrollBar().setValue(0)
        self.setWindowTitle(
            tr(dest)
            + ' · FDB Desktop'
            + (' · Encrypted' if storage.protection else '')
            + (' Demo' if self.demo else ' Portable' if self.portable else '')
        )

    def refresh(self) -> None:
        """Reload the current profile and redraw the active page."""
        self.state = storage.load()
        if self.undo_exclusion and self.undo_exclusion.after != self.state:
            self.undo_exclusion = None
        self.go(self.history[self.index], False)

    # The screen shows a snapshot. Run local edits against fresh records under the CLI lock and
    # reject stale selections. Collect confirmations before taking this lock.
    def mutate(self, action: Callable[[State], Result]) -> Result:
        """Apply a local edit under the CLI lock if the displayed state is current."""
        with storage.one_at_a_time():
            current = storage.load()
            if current != self.state:
                self.state = current
                self.refresh()
                raise errors.Oops(
                    'Records changed in another window. Review the refreshed list and try again.'
                )
            result = action(current)
            storage.save(current)
        # Publish the undo point only after a successful save, before rebuilding the list.
        self.undo_exclusion = result if isinstance(result, brokers.Exclusion) else None
        self.refresh()
        return result

    def wizard(self, create: bool = False) -> None:
        """Edit or create a profile and reset navigation only on acceptance."""
        if self.demo:
            return self.demo_notice()
        wizard = Wizard(self, create)
        try:
            result = wizard.exec()
            if wizard.protect_requested:
                from .unlock import open_protected

                open_protected(self)
            elif result:
                self.reset()
                self.notice.setText('Profile saved on this device. No mail was sent.')
        finally:
            wizard.deleteLater()

    def reset(self) -> None:
        """Discard navigation and reload the newly selected profile."""
        self.undo_exclusion = None
        self.attention.last = None
        self.filters.clear()
        self.sorts.clear()
        self.history = []
        self.index = -1
        self.state = storage.load()
        self.rebuild()

    def run(self, *args: str) -> None:
        """Run one interactive worker and process successful update proposals."""
        if self.demo:
            return self.demo_notice()
        if not args:
            return
        if self.portable and '--remember' in args:
            raise errors.Oops('Remembering a password is disabled in portable mode.')
        if args[0] == 'send' or '--send' in args or (args[0] == 'optout-all' and '--preview' not in args):
            if not confirm(
                self,
                'Continue to sending?',
                'This command can send mail using the current profile. Check the request list and recipients first. Continue?',
            ):
                return
        session = Session(self, list(args))
        try:
            session.exec()
            output = session.view.toPlainText().strip() if session.success else ''
        finally:
            session.deleteLater()
        if args[0] == 'desktop-update' and len(args) == 1:
            target, _, branch = output.partition(' ')
            import re

            if re.fullmatch('[a-f0-9]{40}', target) and confirm(
                self,
                'Update from GitHub?',
                'Fast-forward from ' + branch + ' to ' + target + '? Restart after updating.',
            ):
                self.run('desktop-update', output)
        if args[0] == 'desktop-release':
            from .system import PROJECT

            link = output
            if link.startswith(PROJECT + '/releases/download/') and confirm(
                self,
                'Download this edition?',
                'Download from ' + link + '? Close FDB before installing. Back up your profile data first.',
            ):
                self.open_path(link)
        self.refresh()

    def open_path(self, path: str | Path) -> None:
        """Delegate a local file or URL to its system handler."""
        if self.demo:
            return self.demo_notice()
        if isinstance(path, str):
            external = QUrl(path)
            if external.scheme() != 'https' or not external.host() or external.userInfo():
                raise errors.Oops('Only HTTPS links without embedded credentials can be opened.')
            if not confirm(
                self,
                'Open external website?',
                'Your browser will contact ' + external.host() + '.\n\n' + path,
            ):
                return
        url = QUrl.fromLocalFile(str(path)) if isinstance(path, Path) else QUrl(path)
        if not QDesktopServices.openUrl(url):
            raise errors.Oops('Could not open ' + str(path))

    def restore(self) -> None:
        """Bring a hidden or minimised window to the foreground."""
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def tray_available(self) -> bool:
        """Never hide the main window if the notification area has disappeared."""
        return self.tray.isVisible() and QSystemTrayIcon.isSystemTrayAvailable()

    def changeEvent(self, event):
        """Defer tray hiding until the window manager finishes minimising."""
        super().changeEvent(event)
        if event.type() == event.Type.WindowStateChange and self.isMinimized() and self.tray_available():
            QTimer.singleShot(0, self.hide_if_minimised)

    def hide_if_minimised(self) -> None:
        """Recheck minimisation before acting on a deferred event."""
        if (
            self.isMinimized()
            and self.tray_available()
            and self.opts.get('minimise_tray', True)
            and not self.closing
        ):
            self.hide()

    def quit(self) -> None:
        """Exit after the active dialog has been dismissed."""
        modal = QApplication.activeModalWidget()
        if modal is not None:
            self.restore()
            modal.raise_()
            return
        self.closing = True
        self.close()
        QApplication.quit()

    def closeEvent(self, event):
        """Honour close-to-tray only while a usable tray icon exists."""
        if not self.closing and self.tray_available() and self.opts.get('close_tray'):
            event.ignore()
            self.hide()
        else:
            if not self.demo and self.isVisible():
                self.opts['geometry'] = bytes(self.saveGeometry().toBase64().data()).decode()
                try:
                    self.manager.save()
                except (OSError, errors.Oops):
                    # Window placement is optional. Never block exit for a busy registry.
                    pass
            self.attention.arm(0, '')
            self.attention.reminder.stop()
            self.tray.hide()
            event.accept()


def main():
    """Start Qt and select the storage mode before reading any profile."""
    app = QApplication(sys.argv)
    app.setApplicationName('FDB Desktop')
    app.setProperty('bodyFont', 'Segoe UI' if sys.platform == 'win32' else app.font().family())
    app.setStyle('Fusion')

    def problem(kind, value, trace):
        """Report unhandled Qt callback errors even in builds without a console."""
        if sys.stderr:
            sys.__excepthook__(kind, value, trace)
        msg = QMessageBox(QMessageBox.Icon.Warning, 'FDB Desktop', '')
        msg.setTextFormat(Qt.TextFormat.PlainText)
        msg.setText(str(value))
        msg.exec()

    sys.excepthook = problem
    frozen = getattr(sys, 'frozen', False)
    folder = Path(sys.executable).parent if frozen else ROOT
    portable = '--portable' in sys.argv or (folder / 'portable.flag').is_file()
    demo = '--demo' in sys.argv
    if not demo and not portable and '--home' in sys.argv and sys.argv[-1] == '--home':
        raise errors.Oops('Choose a folder after --home.')
    if portable and not demo:
        os.environ['FDB_HOME'] = str(folder / 'Data')
    elif not demo and '--home' in sys.argv:
        os.environ['FDB_HOME'] = sys.argv[sys.argv.index('--home') + 1]
    with sandbox() if demo else nullcontext():
        if not demo:
            from .protection import MARKER
            from .unlock import choose

            base = storage.home()
            if (base / MARKER).exists():
                raise errors.Oops('Select the parent folder of the protected workspace.')
            # A missing header in a nonempty encrypted home must not silently
            # send a returning user into the unencrypted first-run flow.
            protected = base / 'Protected'
            if (
                protected.exists() and any(storage.private_folder(protected).iterdir())
            ) or '--protected' in sys.argv:
                if not choose(base):
                    return
        win = Window(portable, demo=demo)
        win.show()
        sys.exit(app.exec())
