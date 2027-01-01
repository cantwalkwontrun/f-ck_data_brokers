"""Read-only review of broker requests, deferred mail and advocacy correspondence."""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

from fuck_data_brokers import advocacy, clock, records, regions, tracker
from fuck_data_brokers.shapes import State

from .representatives import office_detail
from .requests import record_reply, request_detail
from .widgets import ActionGrid, button, chosen, label, populate, preview, table

if TYPE_CHECKING:
    from .app import Window


class Action(NamedTuple):
    """Keep each visible item linked to its source record after sorting."""

    priority: int
    when: float
    kind: str
    ref: str
    name: str
    reason: str


def pending(state: State) -> list[Action]:
    """Group by urgency without invoking chase or changing any reply state."""
    now = clock.now()
    result = []
    skipped = set(state.get('skip', []))
    queued = {item['ref'] for item in state.get('mail', [])}
    for ref, request in state['requests'].items():
        key = request['broker']
        broker = state['brokers'].get(key)
        if not broker or key in skipped or broker.get('left_out') or not regions.allowed(state, request):
            continue
        due = request.get('due_at') or 0
        waiting = tracker.waiting_for_reply(request)
        if waiting and due and due < now:
            priority, reason = 0, 'Overdue'
        elif ref in queued:
            priority, reason = 1, 'Review follow-up'
        elif records.form_waiting(request):
            priority, reason = 2, 'Review form'
        elif request['state'] == 'draft':
            priority, reason = 3, 'Review draft'
        elif waiting:
            priority, reason = 4, 'Awaiting reply'
            if due and due <= now + 7 * clock.DAY:
                priority, reason = 1, 'Due within 7 days'
        elif request['state'] in ('refused', 'bounced', 'id_wall', 'form_blocked', 'form_followup'):
            priority, reason = 1, tracker.STATE_WORDS[request['state']].capitalize()
        else:
            continue
        result.append(Action(priority, due if waiting else 0, 'Broker', ref, broker['name'], reason))

    for ref, letter in state.get('advocacy', {}).items():
        if letter.get('closed') or letter.get('answered'):
            continue
        when = 0
        if not letter['sent']:
            priority, reason = 3, 'Review draft'
        elif len(letter['matches']) > letter.get('reviewed', 0):
            priority, reason = 0, 'Possible reply'
        else:
            when = letter.get('remind', letter['sent'] + 30 * clock.DAY)
            priority, reason = (1, 'Consider follow-up') if advocacy.due(letter) else (4, 'Awaiting reply')
        result.append(Action(priority, when, 'Representative', ref, letter['office'], reason))
    for i, text in enumerate(state.get('to_read', [])):
        result.append(Action(0, 0, 'Mailbox', str(i), 'Set aside for review', text))
    return sorted(result, key=lambda item: (item.priority, item.when, item.name.casefold()))


def page_actions(window: Window) -> None:
    """Open the source record only after the user selects an action."""
    items = pending(window.state)
    window.intro(
        'Overdue requests and possible replies appear first. Representative dates are personal reminders. Refresh to recalculate.'
    )
    grid = table(['Contact', 'Type', 'Next step', 'Due or reminder'], 'Action centre')
    populate(
        grid,
        [
            (
                i,
                item.name,
                item.kind,
                item.reason if item.kind != 'Mailbox' else 'Read notice',
                clock.day(item.when) if item.when else '',
            )
            for i, item in enumerate(items)
        ],
        sort=False,
    )
    window.box.addWidget(grid, 1)

    def review():
        """Route the stored item index to its own history, even after table sorting."""
        item = items[chosen(grid)]
        if item.kind == 'Representative':
            office_detail(window, item.ref)
        elif item.kind == 'Broker':
            request_detail(window, item.ref)
        else:
            preview(window, item.name, item.reason)

    grid.activated.connect(review)
    if not items:
        window.box.addWidget(label('No outstanding items for this profile.'))
    open_item = button('Review selected', review, True)
    reply = button('Record reply', lambda: record_reply(window, items[chosen(grid)].ref))

    def selected():
        """Allow reply recording only for broker requests that have been sent."""
        rows = grid.selectionModel().selectedRows()
        open_item.setEnabled(bool(rows))
        item = items[chosen(grid)] if rows else None
        reply.setEnabled(
            bool(item and item.kind == 'Broker' and window.state['requests'][item.ref].get('sent_at'))
        )

    grid.itemSelectionChanged.connect(selected)
    selected()
    window.box.addWidget(
        ActionGrid(
            open_item,
            reply,
            button('Refresh', window.refresh),
            button('Check inbox', lambda: window.run('inbox')),
            button('Broker requests', lambda: window.go('Requests')),
            button('Contact representatives', lambda: window.go('Advocacy')),
        )
    )
