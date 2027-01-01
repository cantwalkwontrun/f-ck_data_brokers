"""Create a disposable preview without opening an existing FDB home."""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from tempfile import TemporaryDirectory

from fuck_data_brokers import advocacy, person, replies, roster, storage, tracker
from fuck_data_brokers.shapes import State

BROKERS = (
    'Maple Signal',
    'Orchard Index',
    'Juniper Search',
    'Birch Metrics',
    'Linden Data',
    'Grove Insights',
)
# Shared with the browser export. Each row holds display name, letter name
# and email. Only the first person has a history when the demo opens.
PEOPLE = (
    ('avery@example.com', 'Avery Exampleton', 'avery@example.com'),
    ('river@example.org', 'River Exampleton', 'river@example.org'),
)
ANSWER = 'We have deleted your personal information from our database.'


def _sample(name: str, email: str, populated: bool = True) -> State:
    """Prepare fictional records and draft files inside the temporary FDB home."""
    state: State = {'profile': None, 'brokers': {}, 'requests': {}}
    person.set_profile(
        state,
        name=name,
        email=email,
        place='california',
        city='Sampleville',
        region='CA',
        country='USA',
        email2='',
    )
    keys = [roster.add_broker(state, broker, f'privacy{i}@example.com') for i, broker in enumerate(BROKERS)]
    if populated:
        drafts = tracker.prepare(state, limit=4, keys=keys[:4])
        tracker.mark_sent(state, [item['ref'] for item in drafts[:2]])
        replies.read_reply(state, drafts[0]['ref'], ANSWER)
        profile = state['profile']
        assert profile is not None
        letter = advocacy.draft(profile, 'Representative Example', 'I want a simpler way to opt out.')
        state['advocacy'] = {letter['ref']: letter}
    return state


def add_sample_profile(window) -> None:
    """Create the empty fictional account on demand inside the disposable demo."""
    if not window.demo:
        return
    from uuid import uuid4

    number = len(window.opts['names']) + 1
    if number == 2:
        label, name, email = PEOPLE[1]
    else:
        name = f'Sample {number}'
        email = label = f'profile{number}@example.org'
    # A tester may have chosen a future sample address as a custom name.
    from .profiles import name_taken

    if name_taken(window.opts['names'], label):
        label = f'Profile {number}'
        while name_taken(window.opts['names'], label):
            label += ' (sample)'
    key = uuid4().hex
    manager = window.manager
    try:
        manager.activate(key)
        manager.options['names'][key] = label
        manager.save(write_state=_sample(name, email, populated=False))
    except Exception:
        manager.restore()
        raise
    window.reset()


@contextmanager
def sandbox() -> Iterator[None]:
    """Select the temporary home before constructing Profiles or loading any state."""
    from .profiles import Profiles

    # Profile activation also changes FDB_HOME. Keep the whole demo or export inside
    # this context and restore the caller's environment even if setup fails.
    original = os.environ.get('FDB_HOME')
    with TemporaryDirectory(prefix='fdb-demo-') as folder:
        try:
            os.environ['FDB_HOME'] = folder
            manager = Profiles()
            label, name, email = PEOPLE[0]
            manager.options['names']['default'] = label
            storage.save(_sample(name, email))
            manager.save()
            yield
        finally:
            if original is None:
                os.environ.pop('FDB_HOME', None)
            else:
                os.environ['FDB_HOME'] = original
