"""Legislator lookup and manually submitted letters."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .app import Window

from PySide6.QtWidgets import QLineEdit, QPlainTextEdit

from fuck_data_brokers import advocacy, clock

from .widgets import (
    ActionGrid,
    button,
    chosen,
    confirm,
    dialog,
    field,
    label,
    populate,
    row,
    table,
    text_view,
)


def page_advocacy(window: Window) -> None:
    """Keep representative letters outside the broker queue."""
    box = window.section('Representatives', 'Review your correspondence and submit each letter yourself.')
    role, url, _ = advocacy.route(window.state['profile'])
    actions = [button('New letter', lambda: compose(window), True)]
    if url:
        actions.append(button('Find your ' + role, lambda: window.open_path(url)))
    box.addWidget(ActionGrid(*actions))
    grid = table(['Office', 'Region', 'Status'], 'Representative letters')
    letters = window.state.get('advocacy', {})
    populate(
        grid,
        [
            (
                ref,
                letter['office'],
                letter['area'],
                advocacy.status(letter).split(' | ')[-1].split(' - search')[0],
            )
            for ref, letter in letters.items()
        ],
    )
    window.box.addWidget(grid, 1)
    grid.activated.connect(lambda: office_detail(window, chosen(grid)))
    window.box.addWidget(
        ActionGrid(
            button('Review letter', lambda: office_detail(window, chosen(grid))),
            button('Check inbox', lambda: window.run('inbox')),
        )
    )


def compose(window: Window) -> None:
    """Save a representative draft outside the broker queue."""
    win, box = dialog(window, 'Write to a representative')
    role, url, _ = advocacy.route(window.state['profile'])
    if url:
        box.addWidget(button('Find your ' + role, lambda: window.open_path(url)))
    office = field(box, 'Verified name and title', QLineEdit())
    detail = field(box, 'Your experience (optional)', QPlainTextEdit())
    if window.demo:
        office.setText('Representative Example')
        office.setReadOnly(True)
        detail.setPlainText('I want a simpler way to opt out.')
        detail.setReadOnly(True)
    box.addWidget(
        label('Follow the office’s contact rules. Keep sensitive details out of your letter.', 'sub', True)
    )
    box.addLayout(row(None, button('Cancel', win.reject), button('Save draft', win.accept, True)))
    if win.exec():
        letter = advocacy.draft(
            window.state['profile'],
            office.text(),
            detail.toPlainText(),
        )
        advocacy.record(window.state['profile'], letter)
        window.refresh()
        office_detail(window, letter['ref'])


def office_detail(window: Window, ref: str) -> None:
    """Review a letter and record a confirmed status change."""
    letter = window.state['advocacy'][ref].copy()
    win, box = dialog(window, letter['office'])
    box.addWidget(label(advocacy.status(letter), 'sub', True))
    text = letter['subject'] + '\n\n' + letter['body']
    box.addWidget(text_view('Letter preview', text))
    action = (
        'Reopen'
        if letter.get('closed') or letter['answered']
        else 'Mark answered'
        if letter['sent']
        else 'Mark sent'
    )
    from PySide6.QtWidgets import QApplication

    box.addLayout(
        row(
            button('Copy', lambda: QApplication.clipboard().setText(text)),
            button('Close', win.reject),
            None,
            button(action, win.accept, True),
        )
    )
    win.resize(650, 520)
    if advocacy.waiting(letter) and len(letter['matches']) > letter.get('reviewed', 0):
        box.addWidget(
            label(
                'Check the original message in your mailbox. A receipt is not a substantive answer.',
                'sub',
                True,
            )
        )
        box.addWidget(button('Reviewed, still waiting', lambda: win.done(2)))
    days = None
    if advocacy.waiting(letter):
        from PySide6.QtWidgets import QSpinBox

        days = QSpinBox()
        days.setRange(1, 365)
        days.setValue(30)
        field(box, 'Remind me in days', days)
        box.addWidget(button('Set reminder', lambda: win.done(3)))
    result = win.exec()
    if result == 3 and days is not None:
        before = letter.copy()
        letter['remind'] = clock.now() + days.value() * clock.DAY
        advocacy.record(window.state['profile'], letter, before)
        window.refresh()
        window.notice.setText(
            'Follow-up reminder saved in Action centre. Possible replies still need review.'
        )
    elif result == 2:
        before = letter.copy()
        letter['reviewed'] = len(letter['matches'])
        advocacy.record(window.state['profile'], letter, before)
        window.refresh()
    elif result and confirm(window, action + '?', 'This updates the history only. No letter will be sent.'):
        # The preview can stay open while another window updates this letter. Pass the
        # original snapshot to record() for its conflict check. These actions only update
        # history.
        before = letter.copy()
        if action == 'Reopen':
            advocacy.reopen(letter)
        else:
            letter['answered' if letter['sent'] else 'sent'] = clock.now()
        advocacy.record(window.state['profile'], letter, before)
        window.refresh()
