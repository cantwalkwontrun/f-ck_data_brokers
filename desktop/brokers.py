"""Broker directory and exact per-profile selection."""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

from fuck_data_brokers.shapes import State

if TYPE_CHECKING:
    from .app import Window

from PySide6.QtWidgets import QLineEdit

from fuck_data_brokers import addresses, errors, kinds, regions, roster, tracker

from .logos import CompanyColumn
from .requests import request_detail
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
from .workspace import remember_sort


def broker_rows(brokers, excluded, known):
    """Build visible broker rows and a search index keyed by broker ID."""
    rows, index = [], {}
    for key, broker in brokers.items():
        if broker.get('same_as') or broker.get('left_out'):
            continue
        email = broker.get('email') or ''
        form = not email and bool(addresses.form_url(broker))
        kind = kinds.kind(key, broker)
        # Positions correspond to the status selector in page_brokers. Change both together and
        # keep the first entry as the unfiltered choice.
        flags = (True, key not in excluded, key in excluded, key in known, key.startswith('me-'), form)
        index[key] = ((broker['name'] + ' ' + email).casefold(), kind, flags)
        rows.append(
            (
                key,
                broker['name'],
                kind,
                'Email' if email else 'Form' if form else 'Manual',
                'Excluded' if key in excluded else 'Included',
            )
        )
    return rows, index


def page_brokers(window: Window) -> None:
    """Render filters and actions against the active broker snapshot."""
    brokers = regions.available(window.state)
    excluded = set(window.state.get('skip', []))
    known = roster.registered_keys(window.state)
    window.intro(
        'Search your local list. Excluding a broker keeps its history and removes its unsent requests.'
    )
    if window.undo_exclusion:
        name = window.undo_exclusion.name
        window.box.addLayout(
            row(
                label(name + ' excluded. Undo before the next record change.', 'sub', True),
                button('Undo exclusion', lambda: undo(window)),
                None,
            )
        )
    search = window.search_field('Search brokers', 'Search names or email addresses')
    rows, index = broker_rows(brokers, excluded, known)
    category = select(['All categories'] + sorted({r[2] for r in rows}))
    status = select(['All brokers', 'Included', 'Excluded', 'Registered', 'Added by me', 'Forms only'])
    category.setAccessibleName('Category')
    status.setAccessibleName('Broker filter')
    window.box.addLayout(row(search, category, status))
    grid = table(['Broker', 'Category', 'Route', 'List'], 'Broker directory')
    window.box.addWidget(grid, 1)
    count = label('', 'sub')
    window.box.addWidget(count)

    populate(grid, rows)
    grid.setItemDelegateForColumn(
        0, CompanyColumn(grid, {k: b.get('website', '') for k, b in brokers.items()})
    )

    def show():
        """Intersect the search, category and status filters using stable broker keys."""
        query = search.text().casefold()
        kind = category.currentText() if category.currentIndex() else ''
        selected = status.currentIndex()
        window.filters['Brokers'] = (search.text(), status.currentText(), category.currentText())
        visible = {
            key
            for key, (text, group, flags) in index.items()
            if query in text and (not kind or group == kind) and flags[selected]
        }
        filter_rows(grid, visible)
        count.setText(f'{len(visible):,} brokers shown   /   {len(excluded)} excluded from this profile')

    def detail():
        """Preview the selected listing without opening any external links."""
        b = brokers[chosen(grid)]
        preview(
            window,
            b['name'],
            '\n\n'.join(str(b.get(k)) for k in ('email', 'website', 'rights_url', 'source') if b.get(k)),
        )

    def toggle():
        """Confirm draft removal on exclusion and allow a direct return to the list."""
        key = chosen(grid)
        if key in excluded or confirm(
            window,
            'Exclude broker?',
            'Remove unsent letters and stop new requests to ' + brokers[key]['name'] + '?',
        ):
            if key in excluded:
                window.mutate(lambda state: roster.skip_keys(state, [key], True))
            else:
                exclude(window, key)

    def draft():
        """Start the single-recipient flow for the current selection."""
        prepare_one(window, chosen(grid))

    for signal in (search.textChanged, status.currentIndexChanged, category.currentIndexChanged):
        signal.connect(show)
    grid.activated.connect(detail)
    query, saved, kind = window.filters.get('Brokers', ('', '', ''))
    search.setText(query)
    status.setCurrentText(saved)
    category.setCurrentText(kind)
    remember_sort(window, grid, 'Brokers')
    show()
    actions = ActionGrid(
        button('Prepare draft', draft, True),
        button('Details', detail),
        button('Exclude / restore', toggle),
        button('Add broker', lambda: add_broker(window)),
        button('Refresh registries', lambda: window.run('brokers')),
        button('Bulk drafts', lambda: window.launch('letters')),
        button('Form requests', lambda: window.launch('forms')),
        button('Guided request', lambda: guide(window)),
        columns=4,
    )
    window.box.addWidget(actions)
    if window.opts.get('simple', True):
        actions.disclose(window.box, 4)


def add_broker(window: Window) -> None:
    """Validate and store a manually supplied broker through the roster."""
    if window.demo:
        return window.demo_notice()
    win, box = dialog(window, 'Add a broker')
    fields = [
        field(box, name, QLineEdit()) for name in ('Company name', 'Privacy email', 'Website (optional)')
    ]
    box.addWidget(
        label(
            'Check the address carefully. Future mail to it may contain your personal information.',
            'sub',
            True,
        )
    )
    box.addLayout(row(None, button('Cancel', win.reject), button('Add broker', win.accept, True)))
    if win.exec():
        name, email, website = (w.text() for w in fields)
        window.mutate(lambda state: roster.add_broker(state, name, email, website))


class Exclusion(NamedTuple):
    """Keep one in-memory undo point for the active profile only."""

    name: str
    before: State
    after: State

    def restore(self, state: State) -> None:
        """Refuse stale undo and restore only fields changed by roster.skip_keys."""
        if state != self.after:
            raise errors.Oops('Records changed. Restore the broker from the list instead.')
        for field_name in ('skip', 'requests', 'mail'):
            if field_name in self.before:
                state[field_name] = self.before[field_name]
            else:
                state.pop(field_name, None)


def exclude(window: Window, key: str) -> None:
    """Retain the exact pre-exclusion queue until another record change."""
    before = window.state

    def apply(current: State) -> Exclusion:
        """Capture the post-exclusion state used to detect intervening edits on undo."""
        roster.skip_keys(current, [key])
        return Exclusion(before['brokers'][key]['name'], before, current)

    window.mutate(apply)


def undo(window: Window) -> None:
    """Restore excluded drafts and follow-ups under the same lock as other edits."""
    change = window.undo_exclusion
    if change:
        window.mutate(change.restore)
        window.notice.setText(change.name + ' restored with its previous requests.')


def prepare_one(window: Window, key: str) -> None:
    """Confirm the recipient and prepare exactly one local draft for review."""
    b = window.state['brokers'][key]
    if key in window.state.get('skip', []):
        raise errors.Oops('Restore this broker before preparing a letter.')
    # Apply the same renewal rules as bulk preparation and lead to the existing history.
    if key in tracker.asked_keys(window.state, not b.get('email')):
        from .workspace import filtered

        filtered(window, 'Requests', b['name'])
        window.notice.setText(
            'Already requested. Review the existing history before preparing another request.'
        )
        return
    route = b.get('email') or addresses.form_url(b) or 'Manual submission'
    if not confirm(
        window,
        'Prepare a request?',
        f'{b["name"]}\n{route}\n\nCreate a local draft with your profile details? No mail will be sent.',
    ):
        return
    made = window.mutate(
        lambda state: tracker.prepare(state, limit=1, match=b['name'], keys=[key], forms=not b.get('email'))
    )
    if made:
        window.go('Requests')
        request_detail(window, made[0]['ref'])
        window.notice.setText(
            'Draft saved. Use Open forms to submit it yourself.'
            if not b.get('email')
            else 'Draft saved. Review recipients on the send page before sending.'
        )
    else:
        window.notice.setText(
            'No new draft. Check existing requests, regional coverage and broker preferences.'
        )


def choices(state: State) -> list[str]:
    """Offer eligible companies without expanding coverage or opting into extra categories."""
    skipped = set(state.get('skip', []))
    known = roster.registered_keys(state) if state.get('registered') else None
    asked = {form: tracker.asked_keys(state, form) for form in (True, False)}
    result = []
    for key, broker in regions.available(state).items():
        form = not broker.get('email')
        if key in skipped or key in asked[form] or (known is not None and key not in known):
            continue
        if not regions.number_email(broker) and tracker.eligible_first(state, key, broker, '', form):
            result.append(key)
    return sorted(result, key=lambda k: state['brokers'][k]['name'].casefold())


def guide(window: Window) -> None:
    """Explain the disclosure, then reuse the single-broker confirmation and preview."""
    win, box = dialog(window, 'Prepare one privacy request')
    box.addWidget(
        label(
            '1. Choose a company you recognise. Sending a request may reveal your name and email to a company that does not have them yet.',
            '',
            True,
        )
    )
    picker = field(box, 'Company', select([]))
    picker.setSizeAdjustPolicy(picker.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    picker.setMinimumContentsLength(30)
    picker.addItem('Choose a broker…', '')
    for key in choices(window.state):
        broker = window.state['brokers'][key]
        picker.addItem(broker['name'] + (' · email' if broker.get('email') else ' · form'), key)
    box.addWidget(
        label(
            '2. Check the destination before creating a local draft. You can close the preview without sending anything.',
            '',
            True,
        )
    )
    box.addWidget(
        label(
            '3. In Requests, use the send page or form to submit it. Mark it sent only after submitting. You can check for replies in the Action centre.',
            '',
            True,
        )
    )
    next_step = button('Check destination', win.accept, True)
    next_step.setEnabled(False)
    picker.currentIndexChanged.connect(lambda i: next_step.setEnabled(i > 0))
    if picker.count() == 1:
        box.addWidget(
            label(
                'No new requests are available. Check existing requests and your broker and region settings.',
                'issue',
                True,
            )
        )
    box.addLayout(row(None, button('Cancel', win.reject), next_step))
    if win.exec() and picker.currentData():
        prepare_one(window, picker.currentData())
