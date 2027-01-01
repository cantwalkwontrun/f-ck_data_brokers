"""One set of window commands for key registration, Help and Settings."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QKeySequenceEdit

from .catalogue import DEFAULTS, PAGE_KEYS, RESERVED, ZOOM_STEP
from .widgets import (
    ActionGrid,
    button,
    chosen,
    confirm,
    dialog,
    field,
    label,
    populate,
    show_issue,
    table,
)


def commands(window):
    """Resolve actions only for the current window."""
    actions = {
        'Back': lambda: window.travel(-1),
        'Forward': lambda: window.travel(1),
        'Search everywhere': window.find_anything,
        'Search current list': window.focus_search,
        'Refresh': window.refresh,
        'Open Help': lambda: window.go('Help'),
        'Open Settings': lambda: window.go('Settings'),
        'Zoom in': lambda: window.zoom(ZOOM_STEP),
        'Zoom in (alternate)': lambda: window.zoom(ZOOM_STEP),
        'Zoom out': lambda: window.zoom(-ZOOM_STEP),
    }
    actions.update({name: lambda dest=name: window.go(dest) for name in PAGE_KEYS})
    for name, keys in bindings(window.opts).items():
        if keys:
            yield keys, actions[name]


def problem(sequence: QKeySequence) -> str:
    """Protect typing, keyboard traversal and common editing commands."""
    if sequence.count() != 1:
        return 'Press one key combination.'
    # PySide supports indexing at runtime but omits it from the type stub.
    chord = sequence[0]  # pyright: ignore[reportIndexIssue]
    key = chord.key()
    mods = Qt.KeyboardModifier
    if key in (
        Qt.Key.Key_unknown,
        Qt.Key.Key_Tab,
        Qt.Key.Key_Backtab,
        Qt.Key.Key_Escape,
        Qt.Key.Key_Return,
        Qt.Key.Key_Enter,
        Qt.Key.Key_Space,
    ):
        return 'Choose another key. This one is reserved for keyboard navigation.'
    if not (
        Qt.Key.Key_F1 <= key <= Qt.Key.Key_F35
        or chord.keyboardModifiers() & (mods.ControlModifier | mods.AltModifier | mods.MetaModifier)
    ):
        return 'Include Ctrl, Alt or Meta, or use a function key.'
    if sequence.toString() in RESERVED:
        return 'This shortcut is reserved for editing or closing a window.'
    return ''


def bindings(options):
    """Accept missing preferences and ignore malformed or conflicting saved keys."""
    overrides = options.get('shortcuts', {})
    result = {}
    for name, default in DEFAULTS.items():
        text = overrides.get(name, default) if isinstance(overrides, dict) else default
        # Missing means inherit. A deliberately cleared binding must survive a restart.
        if text == '':
            result[name] = ''
            continue
        sequence = QKeySequence(text) if isinstance(text, str) else QKeySequence()
        keys = default if problem(sequence) else sequence.toString()
        result[name] = keys if keys not in result.values() else ''
    return result


def display(text):
    """Show platform-specific key names while persisting portable Qt strings."""
    return QKeySequence(text).toString(QKeySequence.SequenceFormat.NativeText) if text else 'Unassigned'


class Recorder(QKeySequenceEdit):
    """Let Escape cancel the dialog even while the key recorder has focus."""

    def keyPressEvent(self, event):
        """Keep other keys under Qt's native sequence handling."""
        if event.key() == Qt.Key.Key_Escape:
            self.window().close()
        else:
            super().keyPressEvent(event)


def shortcut_table(window, box):
    """Keep editing separate from the enable switch and unsaved appearance changes."""
    grid = table(['Action', 'Shortcut', 'Default'], 'Keyboard shortcuts')
    box.addWidget(grid)
    box.addWidget(
        label(
            'Select an action and press Enter or double-click to edit. Changes apply to all profiles immediately.',
            'sub',
            True,
        )
    )

    def render(selected=None):
        """Rebuild in default action order so the edited row can regain focus."""
        keys = bindings(window.opts)
        populate(
            grid,
            [(name, name, display(keys[name]), display(default)) for name, default in DEFAULTS.items()],
            sort=False,
        )
        grid.setSortingEnabled(False)
        grid.setCurrentCell(list(DEFAULTS).index(selected) if selected else 0, 0)

    def save(keys, selected=None):
        """Store only overrides so new defaults reach untouched bindings."""
        window.opts['shortcuts'] = {name: value for name, value in keys.items() if value != DEFAULTS[name]}
        window.manager.save()
        window.configure_shortcuts()
        render(selected)
        grid.setFocus()
        window.notice.setText('Keyboard shortcuts saved.')

    def edit():
        """Record one combination in a modal dialog isolated from window shortcuts."""
        name = chosen(grid)
        keys = bindings(window.opts)
        win, layout = dialog(window, 'Shortcut for ' + name)
        layout.addWidget(label('Press a new combination, then choose Assign. Escape cancels.', 'sub', True))
        editor = field(layout, 'New shortcut', Recorder())
        editor.setMaximumSequenceLength(1)
        editor.setKeySequence(QKeySequence(keys[name]))
        warning = label('', 'issue', True)
        warning.hide()
        layout.addWidget(warning)

        def assign(value):
            """Check conflicts before accepting the dialog, with an empty value meaning Clear."""
            message = problem(QKeySequence(value)) if value else ''
            if value and not message:
                for other, assigned in keys.items():
                    if name != other and value == assigned:
                        message = f'Already assigned to {other}. Clear that shortcut first.'
                        break
            if message:
                show_issue(warning, editor, message)
                return
            keys[name] = value
            win.accept()

        layout.addWidget(
            ActionGrid(
                button('Clear', lambda: assign('')),
                button('Use default', lambda: assign(DEFAULTS[name])),
                button('Cancel', win.reject),
                button('Assign', lambda: assign(editor.keySequence().toString()), True),
                columns=4,
            )
        )
        editor.setFocus()
        if win.exec():
            save(keys, name)

    def reset():
        """Confirm before removing the custom bindings shared by every profile."""
        if confirm(window, 'Restore shortcuts', 'Replace all custom shortcuts with the defaults?'):
            save(DEFAULTS)

    grid.activated.connect(lambda index: edit())
    box.addWidget(ActionGrid(button('Edit shortcut', edit), button('Restore all defaults', reset)))
    render()
