"""Workspace overview, shared navigation destinations and tool catalogue."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .app import Window

from PySide6.QtWidgets import QPushButton

from fuck_data_brokers import cli, laws

from .credits import CREDITS
from .faq import PREVIEW_COUNT, QUESTIONS
from .i18n import tr
from .requests import request_grid
from .system import PROJECT
from .widgets import (
    ActionGrid,
    button,
    chosen,
    filter_rows,
    label,
    populate,
    row,
    table,
)
from .workspace import filtered, groups, metric


def page_overview(window: Window) -> None:
    """Summarise pending, contacted and resolved broker requests."""
    profile = window.state['profile']
    letters = list(window.state['requests'].values())
    region = laws.PLACES[profile['place']][0]
    window.box.addWidget(label(region + ' · ' + profile['name'], 'sub', True))
    if not letters:
        window.intro(
            'Choose Browse brokers, select a company and use Prepare draft. You can review the letter before deciding whether to send it.'
        )
    from .brokers import guide

    actions = ActionGrid(
        button('Guide me through a request', lambda: guide(window), not letters),
        button('Browse brokers', lambda: window.go('Brokers'), bool(letters)),
        button('Check inbox', lambda: window.run('inbox')),
        button('Action centre', lambda: window.go('Action centre')),
        button('Contact representatives', lambda: window.go('Advocacy')),
        button('Privacy dashboard', lambda: window.go('Privacy')),
    )
    window.box.addWidget(actions)
    if window.opts.get('simple', True):
        actions.disclose(window.box, 2)
    totals = row()
    for role, (title, refs) in zip(('draft', 'sent', 'done'), groups(window.state).items()):
        totals.addWidget(metric(window, role, title, len(refs)), 1)
    window.box.addLayout(totals)
    window.box.addLayout(
        row(
            label(tr('Recent requests'), 'heading', True),
            None,
            button('View all', lambda: filtered(window, 'Requests')),
        )
    )
    if letters:
        request_grid(window, letters[-8:], compact=True)
    else:
        box = window.section(
            'No requests yet',
            'You can also check which companies are covered in your region. A preview sends nothing.',
        )
        box.addLayout(
            row(button('Preview regional coverage', lambda: window.run('optout-all', '--preview')), None)
        )
    if not letters:
        window.box.addStretch()
    window.intro(
        'Resolved includes brokers reporting deletion or no matching record. FDB cannot independently confirm deletion.'
    )


def page_tools(window: Window) -> None:
    """Filter the CLI catalogue and launch a selected tool."""
    window.intro(
        'Browse extra FDB tools for forms, broker corrections and mailbox sorting. '
        + (
            'Running tools is disabled in the demo.'
            if window.demo
            else 'Choose a tool to review its options for the active profile.'
        )
    )
    commands = {key: text for key, text, _ in cli.COMMANDS if key not in ('update-list', 'mcp')}
    search = window.search_field('Search tools', 'Search tools, e.g. inbox, forms or telecom')
    window.box.addWidget(search)
    grid = table(['What it does', 'Command'], 'All tools')
    window.box.addWidget(grid, 1)

    def show():
        """Match both the CLI command name and its visible description."""
        query = search.text().lower()
        filter_rows(grid, {key for key, text in commands.items() if query in (key + text).lower()})

    populate(grid, [(key, text, key) for key, text in commands.items()])
    search.textChanged.connect(show)
    launch = button('Open tool', lambda: window.launch(chosen(grid)), not window.demo)
    launch.setEnabled(False)
    if not window.demo:
        grid.activated.connect(lambda: window.launch(chosen(grid)))
        grid.itemSelectionChanged.connect(
            lambda: launch.setEnabled(bool(grid.selectionModel().selectedRows()))
        )
    window.box.addLayout(row(launch, None))


def add_faq(window: Window) -> None:
    """Filter the local guide without recreating controls or moving keyboard focus."""
    box = window.section('Frequently asked questions')
    search = window.search_field('Search help', 'Search all questions and answers')
    search.setClearButtonEnabled(True)
    box.addWidget(search)
    more = QPushButton()
    more.setCheckable(True)
    box.addLayout(row(more, None))

    entries = []
    for question, answer in QUESTIONS:
        title = label(question, 'heading', True)
        body = label(answer, 'sub', True)
        box.addWidget(title)
        box.addWidget(body)
        entries.append(((question + ' ' + answer).casefold(), title, body))
    empty = label('No matching questions. Try fewer words or clear the search.', 'sub', True)
    box.addWidget(empty)

    def filter_help():
        """Search every answer, then restore the previous expansion when cleared."""
        terms = search.text().casefold().split()
        found = False
        for index, (text, title, body) in enumerate(entries):
            visible = (
                all(term in text for term in terms) if terms else more.isChecked() or index < PREVIEW_COUNT
            )
            title.setVisible(visible)
            body.setVisible(visible)
            found |= visible
        empty.setVisible(not found)
        more.setVisible(not terms)
        caption = 'Show fewer questions' if more.isChecked() else f'Show all {len(entries)} questions'
        more.setText(caption)
        more.setAccessibleName(caption)

    more.toggled.connect(filter_help)
    search.textChanged.connect(filter_help)
    filter_help()


def page_help(window: Window) -> None:
    """Keep help available before setup, including when no profile exists."""
    add_faq(window)
    window.box.addLayout(row(button('Credits and links', lambda: window.go('Credits')), None))
    from .shortcuts import shortcut_table

    box = window.section(
        'Keyboard and voice control',
        'Use Tab or Shift+Tab to move between controls and Space to activate a button. '
        'Use your operating system’s voice controls to select buttons by name or show numbered targets.',
    )
    shortcut_table(window, box)
    window.box.addStretch()


def page_credits(window: Window) -> None:
    """Present attribution and community resources without requiring a profile."""
    window.section(*CREDITS[0])
    box = window.section(
        'Project and community links',
        'External links are disabled in the demo.' if window.demo else 'Links open in your browser.',
    )
    links = []
    for title, link in [
        ('Help and discussions', PROJECT + '/discussions'),
        ('Readme', PROJECT + '#readme'),
        ('GitHub repository', PROJECT),
        ('Report an issue', PROJECT + '/issues'),
        ('Discord', 'https://agent.garrettstimpson.ca/discord'),
        ('Reddit · search for FDB', 'https://www.reddit.com/search/?q=f-ck_data_brokers'),
        ('X · @build23w', 'https://x.com/build23w'),
        ('Privacy policy', PROJECT + '/blob/main/policy.md'),
    ]:
        link_button = button(title, lambda url=link: window.open_path(url), icon='external')
        link_button.setEnabled(not window.demo)
        links.append(link_button)
    box.addWidget(ActionGrid(*links, columns=4))

    for heading, detail in CREDITS[1:]:
        window.section(heading, detail)
    window.box.addStretch()
