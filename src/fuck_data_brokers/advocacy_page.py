"""The private advocacy page, rebuilt with the other FDB pages."""

from __future__ import annotations

from html import escape
from typing import Any

from . import advocacy, civic, clock, pages
from .shapes import State


def timeline(letter: dict[str, Any]) -> list[tuple[int, str]]:
    events = [(letter[key], label) for key, label in [('created', 'Draft saved'), ('sent', 'Marked sent'),
              ('answered', 'Answer confirmed'), ('closed', 'Closed')] if letter.get(key)]
    events += [(stamp, letter.get('hints', {}).get(key, 'Possible reply')) for key, stamp in letter['matches'].items()]
    events += [(when, note) for when, note in letter.get('notes', [])]
    return sorted(events)


def write(state: State) -> str:
    data = civic.load()
    row = civic.info(state['profile'], data)
    letters = state.get('advocacy', {})
    e = escape
    counts = advocacy.summary(letters)
    intro = ('<strong>' + e(row['code']) + '</strong> &middot; Coverage ' + e(row['coverage']) +
             ' &middot; Snapshot ' + clock.day(data['generated']) +
             '<br>FDB broker template: ' + e(row['basis'] or 'Check the local rules') +
             '<br><a rel="noreferrer" href="' + e(row['source']) + '">' + e(row['title']) + '</a> &middot; Reviewed ' + e(row['checked']))
    if row.get('effective'):
        intro += '<br>Check commencement on ' + e(row['effective'])
    intro += '<br>' + ' &middot; '.join(str(n) + ' ' + key.replace('_', ' ') for key, n in counts.items())
    intro += '<br>Use <code>advocate</code> to find an office, check your inbox or update a letter. Keep this page private.'
    if row['bills']:
        intro += '</p><h2>Possible legislative matches</h2><p>Check the source for current status. A bill may never become law.</p><ul>'
        for item in row['bills']:
            intro += '<li><a rel="noreferrer" href="' + e(item['source']) + '">' + e(item['title']) + '</a></li>'
        intro += '</ul><p>'
    cards = []
    for i, letter in enumerate(letters.values(), 1):
        events = ''.join('<li>' + clock.day(stamp) + ' &middot; ' + e(note) + '</li>' for stamp, note in timeline(letter))
        cards.append('<section><h2>' + str(i) + '. ' + e(letter['office']) + '</h2><p>' + e(advocacy.status(letter)) +
                     '</p><ol>' + events + '</ol><details><summary>Original draft</summary><p>' + e(letter['subject']) +
                     '</p><pre>' + e(letter['body']) + '</pre><button data-copy="' + e(letter['body']) +
                     '">Copy letter</button></details></section>')
    return pages.write_page('advocacy.html', 'Privacy advocacy', 'representative letters', intro, cards)
