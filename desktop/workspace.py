"""Navigation helpers shared by Overview, the command palette and list pages."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLineEdit, QListWidget, QVBoxLayout

from fuck_data_brokers import records, regions

from .catalogue import PAGE_KEYS
from .faq import QUESTIONS
from .i18n import display_number, tr
from .widgets import button, dialog, field, label, row


def groups(state):
    """Count eligible messages separately from requests with multiple follow-ups."""
    sent = [r for r in state['requests'].values() if r.get('sent_at')]
    return {
        'Ready to send': [m['ref'] for m in records.unsent(state)],
        'Contacted': [r['ref'] for r in sent],
        'Resolved': [r['ref'] for r in sent if r['state'] in ('done', 'no_record')],
    }


def filtered(window, page, query='', status=''):
    """Explicit navigation replaces old filters, including hidden category restrictions."""
    window.filters[page] = (query, status, '')
    window.go(page)


def metric(window, role, title, count):
    """Make the whole tile accessible to keyboard and speech users."""
    tile = button('', lambda: filtered(window, 'Requests', status=title))
    tile.setObjectName(role)
    number = display_number(count)
    tile.setAccessibleName(tr(title) + ' ' + number)
    column = QVBoxLayout(tile)
    column.setContentsMargins(16, 12, 16, 12)
    column.setSpacing(4)
    for caption in (label(tr(title), 'sub', True), label(number, 'number')):
        caption.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        column.addWidget(caption)
    tile.setMinimumHeight(column.sizeHint().height())
    return tile


def remember_sort(window, grid, page):
    """Keep sort choices in this window only. Search terms never go into desktop.json."""
    header = grid.horizontalHeader()
    if page in window.sorts:
        grid.sortItems(*window.sorts[page])
    header.sortIndicatorChanged.connect(lambda col, order: window.sorts.update({page: (col, order)}))


def destinations(state):
    """Return plain text and stable identifiers, without indexing private letter bodies."""
    for name in PAGE_KEYS:
        yield tr(name), 'page', name
    for question, *_ in QUESTIONS:
        yield 'Help · ' + question, 'Help', question
    for term in (
        'Language and region',
        'Keyboard shortcuts',
        'Mailbox',
        'Accessibility',
        'Backup',
        'Reminders',
    ):
        yield 'Settings · ' + tr(term), 'page', 'Settings'
    if not state.get('profile'):
        return
    for ref, r in state['requests'].items():
        name = state['brokers'].get(r['broker'], {}).get('name', r['broker'])
        yield f'Request · {name} · {ref}', 'request', ref
    for ref, letter in state.get('advocacy', {}).items():
        yield 'Advocacy · ' + letter['office'], 'letter', ref
    for broker in regions.available(state).values():
        yield 'Broker · ' + broker['name'], 'Brokers', broker['name']


def palette(window):
    """Resolve the selected record after closing the dialog. Limit work per keystroke."""
    from .representatives import office_detail
    from .requests import request_detail

    win, box = dialog(window, 'Search everywhere', 620)
    query = field(box, 'Pages, brokers, requests, offices and help', QLineEdit())
    results = QListWidget()
    results.setAccessibleName('Search results')
    box.addWidget(results)
    entries = list(destinations(window.state))
    shown = []

    def update():
        """Keep the displayed row index aligned with its destination."""
        shown.clear()
        results.clear()
        words = query.text().casefold().split()
        for title, kind, key in entries:
            if all(word in title.casefold() for word in words):
                shown.append((kind, key))
                results.addItem(title)
                if len(shown) == 100:
                    break
        results.setCurrentRow(0)
        go.setEnabled(bool(shown))

    go = button('Open', win.accept, True)
    box.addLayout(row(None, button('Cancel', win.reject), go))
    query.textChanged.connect(update)
    query.returnPressed.connect(go.click)
    results.itemActivated.connect(win.accept)
    update()
    if not win.exec() or results.currentRow() < 0:
        return
    kind, key = shown[results.currentRow()]
    if kind == 'page':
        window.go(key)
    elif kind == 'request':
        request_detail(window, key)
    elif kind == 'letter':
        office_detail(window, key)
    else:
        filtered(window, kind, key)
        if window.search:
            window.search.setText(key)
