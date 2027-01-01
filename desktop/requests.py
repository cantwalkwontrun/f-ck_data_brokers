"""Request previews, follow-ups, response classification and report links."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .app import Window

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QPlainTextEdit, QStyle, QTableWidgetItem

from fuck_data_brokers import clock, pages, storage

from .i18n import display_day, tr
from .logos import CompanyColumn
from .theme import tone
from .widgets import (
    ActionGrid,
    button,
    chosen,
    confirm,
    dialog,
    field,
    filter_rows,
    label,
    populate,
    preview,
    row,
    select,
    table,
)
from .workspace import groups, remember_sort


class CalendarItem(QTableWidgetItem):
    """Sort by the original UTC day, regardless of local day/month order."""

    def __init__(self, iso: str):
        """Keep display text independent of the chronological key."""
        super().__init__(display_day(iso))
        self.iso = iso

    def __lt__(self, other):
        """Compare ISO keys even when displaying month first."""
        return self.iso < other.iso


def date(stamp: float | None) -> CalendarItem:
    """Display an optional request timestamp as a calendar day."""
    return CalendarItem(clock.day(stamp) if stamp else '')


def request_detail(window: Window, ref: str) -> None:
    """Show the original draft, activity log and pending follow-ups."""
    r = window.state['requests'][ref]
    b = window.state['brokers'][r['broker']]
    next_steps = {
        'refused': 'Review the reason in your mailbox. Keep the response and check the regional source before considering a complaint.',
        'bounced': 'Verify the address or look for an official request form before trying again.',
        'id_wall': 'Check the official site before sharing any further identity documents.',
        'form_blocked': 'Open Tools and look for formproblem to record the issue.',
        'draft': 'Check the recipient and personal information below before sending.',
        'sent': 'Check your inbox and record a reply when it arrives.',
    }
    parts = [
        r['ref'],
        'Recipient: ' + (b.get('email') or b.get('rights_url') or 'Manual'),
        next_steps.get(r['state'], 'Review the latest outcome below.'),
        'Activity and response history\n' + '\n'.join(r.get('log', [])),
        'Original request\n' + r.get('subject', '') + '\n\n' + r.get('body', ''),
    ]
    for m in window.state.get('mail', []):
        if m['ref'] == ref:
            parts.append('Pending follow-up\n' + m['subject'] + '\n\n' + m['body'])
    parts.append(
        'FDB records response outcomes. Read the original message in your mailbox using the reference above.'
    )
    preview(window, b['name'], '\n\n'.join(parts))


# Group by the next action. Preserve the detailed status wording in the table.
REQUEST_TONES = {
    'draft': 'draft',
    'answer_waiting': 'draft',
    'form': 'draft',
    'form_followup': 'draft',
    'sent': 'sent',
    'acknowledged': 'sent',
    'answered': 'sent',
    'done': 'done',
    'no_record': 'done',
    'id_wall': 'rose',
    'bounced': 'rose',
    'refused': 'rose',
    'form_blocked': 'rose',
    'suppressed': 'accent',
}


class RequestStatus(CompanyColumn):
    """Tint complete rows at draw time so theme changes preserve selection and sort."""

    def __init__(self, grid, websites, records):
        """Reuse the filter index so sorting never detaches colour from a request."""
        super().__init__(grid, websites)
        self.records = records

    def role(self, index):
        """Resolve the original status code after sorting or filtering."""
        record = self.records.get(index.data(Qt.ItemDataRole.UserRole))
        return REQUEST_TONES.get(record[1]) if record else None

    def paint(self, painter, option, index):
        """Draw under the native label because Qt's item borders mask backgroundBrush."""
        if not option.state & QStyle.StateFlag.State_Selected:
            role = self.role(index)
            if role:
                painter.fillRect(option.rect, QColor(tone('wash' if role == 'accent' else role + '_bg')))
        super().paint(painter, option, index)

    def initStyleOption(self, option, index):
        """Keep selected text under native control and accent just the status."""
        super().initStyleOption(option, index)
        if index.column() == 1 and not option.state & QStyle.StateFlag.State_Selected:
            role = self.role(index)
            if role:
                option.palette.setColor(QPalette.ColorRole.Text, QColor(tone(role)))


# Overview uses the compact table. Keep filter signal connections in the full view because
# the compact view has no search or status controls.
def request_grid(window: Window, letters, compact=False):
    """Render an overview table or the full searchable request list."""
    grid = table(['Broker', 'Status', 'Sent', 'Due'], 'Privacy requests')
    grid.setObjectName('requestRows')
    grouped: dict[str, set] = {}
    search = status = None
    if not compact:
        search = window.search_field('Search requests', 'Find a broker or request reference')
        grouped = {key: set(refs) for key, refs in groups(window.state).items()}
        status = select(['All statuses'] + sorted({r['state'] for r in letters}) + list(grouped))
        status.setAccessibleName(tr('Request status'))
        for i in range(status.count()):
            key = status.itemText(i)
            status.setItemData(i, key)
            if key in grouped:
                status.setItemText(i, tr(key))
            elif tr(key.capitalize()) != key.capitalize():
                status.setItemText(i, tr(key.capitalize()))
        window.box.addLayout(row(search, status))

    rows, index, websites = [], {}, {}
    for r in letters:
        broker = window.state['brokers'].get(r['broker'], {})
        name = broker.get('name', r['broker'])
        websites[r['ref']] = broker.get('website', '')
        index[r['ref']] = ((name + ' ' + r['ref']).casefold(), r['state'])
        rows.append(
            (
                r['ref'],
                name,
                tr(r['state'].replace('_', ' ').capitalize()),
                date(r['sent_at']),
                date(r['due_at']),
            )
        )
    populate(grid, rows)
    grid.setItemDelegate(RequestStatus(grid, websites, index))
    if compact:
        grid.sortItems(2, Qt.SortOrder.DescendingOrder)
    elif search is not None and status is not None:

        def show():
            """Match references and broker names while comparing the original status codes."""
            query = search.text().casefold()
            selected = status.currentData() if status.currentIndex() else ''
            window.filters['Requests'] = (search.text(), selected, '')
            filter_rows(
                grid,
                {
                    ref
                    for ref, (text, stage) in index.items()
                    if query in text
                    and (not selected or stage == selected or ref in grouped.get(selected, ()))
                },
            )

        search.textChanged.connect(show)
        query, saved, _ = window.filters.get('Requests', ('', '', ''))
        search.setText(query)
        status.setCurrentIndex(max(0, status.findData(saved)))
        status.currentIndexChanged.connect(show)
        remember_sort(window, grid, 'Requests')
        show()
        if status.currentData() == 'Ready to send':
            window.intro(
                'This view groups all queued messages for the same request. Open its history to review each follow-up.'
            )
    grid.activated.connect(lambda: request_detail(window, chosen(grid)))
    window.box.addWidget(grid, 1)
    if not compact:
        window.box.addWidget(
            ActionGrid(
                button('Preview and history', lambda: request_detail(window, chosen(grid)), True),
                button('Record reply', lambda: record_reply(window, chosen(grid))),
                button('Mark sent', lambda: mark_sent(window, chosen(grid))),
            )
        )


def record_reply(window: Window, ref: str) -> None:
    """Classify supplied reply text against the selected request."""
    from pathlib import Path

    from PySide6.QtWidgets import QFileDialog

    from fuck_data_brokers import inbound, replies

    win, box = dialog(window, 'Review a reply')
    text = field(box, 'Paste the reply or open a saved email', QPlainTextEdit())
    if window.demo:
        from .demo import ANSWER

        text.setPlainText(ANSWER)
        text.setReadOnly(True)

    def load():
        """Load a saved reply into the editor for review before classification."""
        if window.demo:
            return window.demo_notice()
        path, _ = QFileDialog.getOpenFileName(win, 'Open reply', '', 'Email or text (*.eml *.txt)')
        if path:
            text.setPlainText(inbound.saved_reply(Path(path)))

    box.addWidget(
        label(
            'The text is used to classify this reply. FDB saves the result and any follow-up draft.',
            'sub',
            True,
        )
    )
    box.addLayout(
        row(
            button('Open email', load), None, button('Cancel', win.reject), button('Record', win.accept, True)
        )
    )
    if win.exec() and text.toPlainText().strip():
        result = window.mutate(lambda state: replies.read_reply(state, ref, text.toPlainText()))
        message = result['meaning']
        answer = result.get('answer')
        if answer:
            route = 'Queued for review' if answer.get('to') else 'Submit this answer manually'
            message += '\n\n' + route + '\n' + answer['subject'] + '\n\n' + answer['body']
        preview(window, 'Response recorded', message)


def mark_sent(window: Window, ref: str) -> None:
    """Record manual submission of the selected draft or follow-up."""
    if window.demo:
        from fuck_data_brokers import tracker

        window.mutate(lambda state: tracker.mark_sent(state, [ref]))
        return
    pending = [item for item in window.state.get('mail', []) if item['ref'] == ref]
    if len(pending) > 1:
        win, box = dialog(window, 'Which follow-up did you send?')
        choice = field(box, 'Message', select([item['label'] + ' · ' + item['subject'] for item in pending]))
        box.addLayout(row(None, button('Cancel', win.reject), button('Continue', win.accept, True)))
        if not win.exec():
            return
        ref += ':' + pending[choice.currentIndex()]['label']
    if confirm(
        window, 'Mark as sent?', 'Only continue if you already sent or submitted ' + ref + ' yourself.'
    ):
        window.run('sent', ref)


def page_requests(window: Window) -> None:
    """Display request history and mailbox actions."""
    window.intro(
        'Review drafts, track deadlines and see what FDB recorded from replies. Double-click a request for its history.'
    )
    window.box.addWidget(
        ActionGrid(
            button('Check inbox', lambda: window.run('inbox')),
            button('Open send page', lambda: open_report(window, pages.write_send_page)),
            button('Send via mailbox', lambda: window.launch('send')),
            button('Check deadlines', lambda: window.run('chase')),
            button('Open forms', lambda: open_report(window, pages.write_forms_page)),
            button('Status report', lambda: open_report(window, pages.write_status_page)),
        )
    )
    request_grid(window, list(window.state['requests'].values()))
    window.intro(
        'For full email text, open your mailbox. FDB keeps the activity log and any prepared answer.'
    )


def open_report(window: Window, writer):
    """Generate a local report under the storage lock before opening it."""
    if window.demo:
        return window.demo_notice()
    with storage.one_at_a_time():
        path = writer(storage.load())
    from pathlib import Path

    if storage.protection:
        from PySide6.QtWidgets import QFileDialog

        from fuck_data_brokers import errors

        if not confirm(
            window,
            'Export a readable copy?',
            'A browser needs an unencrypted HTML file. Anyone with access to this copy can read it. Choose a new file outside the encrypted workspace and remove it when finished.',
        ):
            return
        filename, _ = QFileDialog.getSaveFileName(window, 'Export readable report', '', 'HTML (*.html)')
        if not filename:
            return
        target = Path(filename)
        if target.suffix.lower() != '.html' or target.resolve().is_relative_to(storage.protection.root):
            raise errors.Oops('Choose a new HTML file outside the encrypted workspace.')
        data = storage.read_record(Path(path))
        with target.open('xb') as output:
            output.write(data)
        path = target
    window.open_path(Path(path))
