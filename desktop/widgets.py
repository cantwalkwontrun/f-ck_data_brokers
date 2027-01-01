"""Native controls and a shared palette for FDB Desktop."""

from html import escape

from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtGui import (
    QAccessible,
    QAccessibleAnnouncementEvent,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLayout,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from fuck_data_brokers import errors

from .artwork import ACTION_ICONS
from .i18n import tr
from .theme import glyph, labelled_icon_size, symbol_colour


def show_issue(message, control, text: str) -> None:
    """Give keyboard and screen reader users the same correction as the inline label."""
    message.setText(text)
    message.show()
    control.setAccessibleDescription(text)
    control.setFocus()
    QAccessible.updateAccessibility(QAccessibleAnnouncementEvent(control, text))


def text_view(title: str, text: str = '') -> QPlainTextEdit:
    """Use plain text for untrusted replies, representative letters and worker output."""
    view = QPlainTextEdit()
    view.setPlainText(text)
    view.setAccessibleName(tr(title))
    view.setReadOnly(True)
    view.setTabChangesFocus(True)
    return view


def label(text, role='', wrap=False):
    """Create a wrapping or single-line plain text label."""
    widget = QLabel()
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setText(str(text))
    widget.setObjectName(role)
    widget.setWordWrap(wrap)
    return widget


class ActivityNotice(QLabel):
    """Reserve footer space only while there is a status message to display."""

    def __init__(self):
        """Keep long messages readable without widening the window."""
        super().__init__()
        self.setWordWrap(True)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setAccessibleName('Activity status')

    def setText(self, text: str) -> None:
        """Collapse an empty notice, including after navigation in demo mode."""
        super().setText(text)
        self.setVisible(bool(text))


class CommandButton(QPushButton):
    """Keep action symbols readable as focus, contrast and zoom change."""

    def __init__(self, text: str, symbol: str, primary: bool):
        """Use the same text as a plain button so shortcuts and speech keep working."""
        super().__init__(text)
        self.symbol = symbol
        self.primary = primary
        self.refresh_icon()

    def refresh_icon(self):
        """Primary buttons switch to the regular text colour on keyboard focus."""
        palette = QApplication.palette()
        colour = palette.highlightedText() if self.primary and not self.hasFocus() else palette.buttonText()
        # A theme change can deliver several events with identical metrics.
        tint = colour.color().name() if self.primary else symbol_colour(self.symbol)
        if self.property('iconTint') != tint:
            self.setProperty('iconTint', tint)
            self.setIcon(glyph(self.symbol, tint, labelled=True))
        size = max(16, round(QApplication.font().pointSizeF() * 1.72))
        self.setIconSize(labelled_icon_size(size))

    def event(self, event: QEvent) -> bool:
        """Update on style changes, never on each paint."""
        result = super().event(event)
        if event.type() in (
            QEvent.Type.StyleChange,
            QEvent.Type.FocusIn,
            QEvent.Type.FocusOut,
            QEvent.Type.ApplicationPaletteChange,
            QEvent.Type.FontChange,
        ) and hasattr(self, 'symbol'):
            self.refresh_icon()
        return result


def button(text, action, primary=False, *, icon=None):
    """Bind a named button to a callback without Qt's checked argument."""
    caption = tr(text).replace('&', '&&')
    symbol = ACTION_ICONS.get(text) if icon is None else icon
    widget = CommandButton(caption, symbol, primary) if symbol else QPushButton(caption)
    widget.setAutoDefault(False)
    widget.setAccessibleName(tr(text))
    widget.clicked.connect(lambda checked=False: action())
    if primary:
        widget.setObjectName('primary')
    return widget


class ActionGrid(QWidget):
    """Arrange related commands in equal columns without changing the keyboard order."""

    def __init__(self, *buttons: QPushButton, columns: int = 3):
        """Keep buttons alive as their positions change on resize or font updates."""
        super().__init__()
        self.setObjectName('commands')
        self.buttons = buttons
        self.limit = min(columns, len(buttons))
        self.active = buttons
        self.columns = 0
        self.grid = QGridLayout(self)
        self.grid.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(10)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.arrange()

    def minimumSizeHint(self) -> QSize:
        """Allow a wide row to collapse all the way to one column."""
        return QSize(max(b.sizeHint().width() for b in self.buttons), self.minimumHeight())

    def disclose(self, box, first: int) -> None:
        """Offer secondary commands in place without destroying their shortcuts."""
        toggle = button('More actions', lambda: expand(toggle.isChecked()))
        toggle.setCheckable(True)

        def expand(opened):
            """Reflow only the visible actions, retaining logical tab order."""
            self.active = self.buttons if opened else self.buttons[:first]
            for control in self.buttons[first:]:
                control.setVisible(opened)
            self.columns = 0
            self.arrange()
            toggle.setText('Fewer actions' if opened else 'More actions')
            toggle.setAccessibleName(toggle.text())

        expand(False)
        box.addLayout(row(toggle, None))

    def arrange(self) -> None:
        """Choose the widest complete rows that fit the longest button label."""
        gap = self.grid.spacing()
        width = max(b.sizeHint().width() for b in self.buttons)
        height = max(b.sizeHint().height() for b in self.buttons)
        count = len(self.active)
        columns = self.limit
        # Only use divisors of the button count so the final row has no empty cells.
        # Reuse the controls on reflow to keep focus, signal connections and tab order.
        while columns > 1 and (count % columns or columns * (width + gap) > self.width() + gap):
            columns -= 1
        if columns != self.columns:
            for button in self.buttons:
                self.grid.removeWidget(button)
            for col in range(self.limit):
                self.grid.setColumnStretch(col, int(col < columns))
            for index, button in enumerate(self.active):
                self.grid.addWidget(button, *divmod(index, columns))
            self.columns = columns
        total = (count // columns) * (height + gap) - gap
        if total != self.minimumHeight():
            self.setFixedHeight(total)

    def event(self, event: QEvent) -> bool:
        """Recheck metrics after Qt applies a theme or resizes the page."""
        if event.type() in (QEvent.Type.Resize, QEvent.Type.LayoutRequest):
            self.arrange()
        return super().event(event)


def row(*items):
    """Lay out widgets horizontally with stretch at each empty position."""
    box = QHBoxLayout()
    box.setSpacing(10)
    for item in items:
        if item is None:
            box.addStretch()
        else:
            box.addWidget(item)
    return box


def panel(name='panel'):
    """Return a styled frame with its padded vertical layout."""
    frame = QFrame()
    frame.setObjectName(name)
    box = QVBoxLayout(frame)
    box.setContentsMargins(20, 18, 20, 18)
    box.setSpacing(10)
    return frame, box


def field(box, title, widget):
    """Associate a caption and accessible name with an input."""
    caption = label(tr(title), wrap=True)
    caption.setBuddy(widget)
    caption.setProperty('fieldKey', title)
    widget.setAccessibleName(tr(title))
    box.addWidget(caption)
    box.addWidget(widget)
    return widget


def select(items, value=None):
    """Populate a choice list and select an optional saved value."""
    w = QComboBox()
    w.addItems(items)
    if value is not None:
        w.setCurrentText(str(value))
    return w


def size_table_rows(grid: QTableWidget) -> None:
    """Fit both new tables and existing rows after an application font change."""
    grid.verticalHeader().setDefaultSectionSize(max(42, grid.fontMetrics().height() + 22))


def table(headers, title):
    """Build a read-only table with single-row selection."""
    grid = QTableWidget(0, len(headers))
    grid.setAccessibleName(tr(title))
    grid.setHorizontalHeaderLabels([tr(h) for h in headers])
    grid.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    grid.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    grid.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
    grid.horizontalHeader().setMinimumSectionSize(110)
    grid.verticalHeader().hide()
    size_table_rows(grid)
    grid.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    grid.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    grid.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    grid.setShowGrid(False)
    grid.setMinimumHeight(208)
    return grid


# Each row starts with its stable record key. Store it on every cell and suspend sorting until
# all cells are filled, or Qt can move a half-written row.
def populate(grid, rows, *, sort=True):
    """Attach stable record keys before enabling column sorting."""
    grid.setSortingEnabled(False)
    grid.setRowCount(len(rows))
    for i, (key, *values) in enumerate(rows):
        for j, value in enumerate(values):
            cell = value if isinstance(value, QTableWidgetItem) else QTableWidgetItem(str(value))
            if not cell.text().strip():
                heading = grid.horizontalHeaderItem(j)
                cell.setData(Qt.ItemDataRole.AccessibleTextRole, f'{heading.text()} not recorded')
            cell.setToolTip(escape(cell.text()))
            cell.setData(Qt.ItemDataRole.UserRole, key)
            grid.setItem(i, j, cell)
    grid.horizontalHeader().setSortIndicator(0 if sort else -1, Qt.SortOrder.AscendingOrder)
    grid.setSortingEnabled(True)
    grid.clearSelection()
    grid.setCurrentCell(-1, -1)


def dialog(parent, title, width=520):
    """Create a modal layout whose dialog is released on completion."""
    win = QDialog(parent)
    win.finished.connect(win.deleteLater)
    win.setWindowTitle(title)
    win.setMinimumWidth(width)
    box = QVBoxLayout(win)
    box.setContentsMargins(24, 22, 24, 22)
    box.setSpacing(12)
    box.addWidget(label(title, 'heading'))
    return win, box


def confirm(parent, title, text):
    """Ask for an explicit decision with No selected by default."""
    msg = QMessageBox(
        QMessageBox.Icon.Question,
        title,
        '',
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        parent,
    )
    msg.setTextFormat(Qt.TextFormat.PlainText)
    msg.setText(text)
    msg.setDefaultButton(QMessageBox.StandardButton.No)
    try:
        return msg.exec() == QMessageBox.StandardButton.Yes
    finally:
        msg.deleteLater()


def preview(parent, title, text):
    """Display copyable text without rendering embedded markup."""
    win, box = dialog(parent, title, 580)
    box.addWidget(text_view(title, text))
    box.addLayout(
        row(
            button('Copy text', lambda: QApplication.clipboard().setText(text)),
            None,
            button('Close', win.accept, True),
        )
    )
    win.resize(720, 560)
    win.exec()


# Keyboard focus can move independently of selection. Resolve actions from the visible selection
# even if the current cell points elsewhere.
def chosen(grid):
    """Return the single visible selection's record key."""
    selected = grid.selectionModel().selectedRows()
    if len(selected) != 1 or grid.isRowHidden(selected[0].row()):
        raise errors.Oops('Select a visible row first.')
    return selected[0].data(Qt.ItemDataRole.UserRole)


def filter_rows(grid, keys):
    """Update visibility by key and clear selections that become hidden."""
    # Never rebuild or re-sort cells for a filter change. The current view may
    # have been sorted by any column, so recover the key from each actual row.
    previously_enabled = grid.updatesEnabled()
    grid.setUpdatesEnabled(False)
    try:
        for i in range(grid.rowCount()):
            hidden = grid.item(i, 0).data(Qt.ItemDataRole.UserRole) not in keys
            if hidden != grid.isRowHidden(i):
                grid.setRowHidden(i, hidden)
        if any(grid.isRowHidden(row.row()) for row in grid.selectionModel().selectedRows()):
            grid.setCurrentCell(-1, -1)
            grid.clearSelection()
    finally:
        grid.setUpdatesEnabled(previously_enabled)
