"""Manage per-profile records and the shared desktop preferences."""

from __future__ import annotations

import json
import os
import re
import uuid
from copy import deepcopy
from pathlib import Path
from typing import Any

from PySide6.QtCore import QLockFile

from fuck_data_brokers import (
    coverage,
    errors,
    person,
    regions,
    registry,
    roster,
    storage,
    tracker,
)
from fuck_data_brokers.shapes import State

from .system import login


def name_taken(names: dict[str, str], label: str, current: str | None = None) -> bool:
    """Use the same comparison in the wizard, setup and locked registry merge."""
    normalised = label.strip().casefold()
    return any(key != current and value.casefold() == normalised for key, value in names.items())


class Profiles:
    """Coordinate the shared preferences file and the selected FDB home."""

    def __init__(self) -> None:
        """Recover orphaned profiles before activating the saved selection."""
        # Capture the shared home before activate() redirects FDB_HOME. Desktop preferences must
        # remain reachable from every profile.
        self.base = storage.home()
        self.file = storage.record_file('desktop.json')
        self.options = self.read()
        self.saved = deepcopy(self.options)
        if not self.file.exists():
            # A CLI user may already have an identity before opening the desktop.
            profile = storage.load().get('profile') or {}
            self.options['names']['default'] = profile.get('email') or 'Profile 1'
        # If the final registry rename failed after a profile was written,
        # keep that account reachable without reading another identity's data.
        if (self.base / 'profiles').exists():
            for path in storage.private_folder(self.base / 'profiles').iterdir():
                if (
                    re.fullmatch('[a-f0-9]{32}', path.name)
                    and path.name not in self.options['names']
                    and path.resolve() == path
                    and (path / 'state.json').is_file()
                ):
                    self.options['names'][path.name] = 'Recovered ' + path.name[:8]
        self.activate(self.options['active'])

    def read(self) -> dict[str, Any]:
        """Read existing preferences or supply first-run defaults."""
        return (
            json.loads(storage.read_record(self.file).decode('utf8'))
            if self.file.exists()
            else {'active': 'default', 'names': {'default': 'Profile 1'}, 'theme': 'System', 'zoom': 100}
        )

    def path(self, key: str) -> Path:
        """Resolve a validated profile ID below the shared home."""
        if key == 'default':
            return self.base
        if not re.fullmatch('[a-f0-9]{32}', key):
            raise errors.Oops('Invalid profile identifier.')
        return storage.private_folder(storage.private_folder(self.base / 'profiles') / key)

    def save(self, *, write_state: State | None = None, startup: bool | None = None) -> None:
        """Merge local changes under the registry lock and undo failed login changes."""
        # One registry spans all profiles. Never copy an old window's active profile
        # or unrelated preferences over a newer selection in another instance.
        lock = QLockFile(str(self.base / 'desktop.lock'))
        if not lock.tryLock(0):
            self.restore()
            raise errors.Oops('Another FDB window is saving settings. Please try again.')
        rollback = None
        try:
            latest = self.read()
            for name, value in self.options.items():
                # Compare startup with disk before merging. Otherwise the new checkbox
                # value masks the transition and the OS registration never runs.
                if (
                    name not in ('names', 'pictures', 'login', 'login_registered')
                    and self.saved.get(name) != value
                ):
                    latest[name] = value
            for key, label in self.options['names'].items():
                if self.saved['names'].get(key) == label:
                    continue
                if name_taken(latest['names'], label, key):
                    raise errors.Oops('This profile name is already in use.')
                latest['names'][key] = label
            # Only merge pictures changed here. Saving unrelated preferences from
            # another window must never restore a thumbnail the user removed.
            pictures = self.options.get('pictures', {})
            saved_pictures = self.saved.get('pictures', {})
            for key in pictures.keys() | saved_pictures.keys():
                if pictures.get(key) != saved_pictures.get(key):
                    if key in pictures:
                        latest.setdefault('pictures', {})[key] = pictures[key]
                    else:
                        latest.get('pictures', {}).pop(key, None)
            if startup is not None:
                previous = latest.get('login', False)
                # Older previews could save True without ever creating a startup entry.
                # Repair that case on explicit settings save, without reviving a choice
                # another window has since disabled.
                changed = startup != self.saved.get('login', False)
                repair = startup and previous and not latest.get('login_registered')
                if (changed and previous != startup) or repair:
                    login(startup, self.base)
                    rollback = previous and not repair
                    latest['login'] = startup
                    latest['login_registered'] = startup
            with storage.private_output(self.file) as out:
                out.write(json.dumps(latest, ensure_ascii=False, indent=2).encode())
                out.flush()
                if write_state is not None:
                    storage.save(write_state)
            self.options['names'] = latest['names']
            self.options['pictures'] = latest.get('pictures', {})
            if startup is not None:
                self.options['login'] = latest.get('login', False)
                self.options['login_registered'] = latest.get('login_registered', False)
            self.saved = deepcopy(self.options)
        except Exception:
            self.restore()
            if rollback is not None:
                login(rollback, self.base)
            raise
        finally:
            lock.unlock()

    # Window.opts holds a reference to this dictionary. Replacing it would leave the window
    # editing stale preferences after a failed save.
    def restore(self) -> None:
        """Restore the last successful selection in place."""
        self.options.clear()
        self.options.update(deepcopy(self.saved))
        self.activate(self.options['active'])

    # FDB_HOME is process-wide and inherited by new workers. Keep profile switches outside
    # active modal jobs. This only selects the home until save() succeeds.
    def activate(self, key: str) -> None:
        """Point core storage and future workers at the selected profile."""
        os.environ['FDB_HOME'] = str(self.path(key))
        self.options['active'] = key

    def personalise(self, label: str, email: str, picture: str) -> None:
        """Save a local display name and thumbnail without rebuilding request letters."""
        # Keep this path separate from setup(), which can rewrite pending drafts.
        # A display name or portrait should never change the sender in a letter.
        key = self.options['active']
        name = label.strip() or email
        if not name or name_taken(self.options['names'], name, key):
            raise errors.Oops('Choose a unique name for this profile.')
        self.options['names'][key] = name
        pictures = self.options.setdefault('pictures', {})
        if picture:
            pictures[key] = picture
        else:
            pictures.pop(key, None)
        self.save()

    def setup(self, label: str, fields: dict[str, Any], create: bool = False) -> None:
        """Validate identity, refresh coverage and redraft eligible requests."""
        old = self.options['active']
        key = uuid.uuid4().hex if create else old
        label = label.strip() or fields['email'].strip()
        if not label or name_taken(self.options['names'], label, key):
            raise errors.Oops('Choose a unique name for this profile.')
        # Validate before creating a directory. Commit the active selection last.
        if create:
            person.set_profile({}, **fields)
        try:
            self.activate(key)
            with storage.one_at_a_time():
                state = storage.load()
                original = state.get('profile') or {}
                settings = {
                    k: original[k] for k in ('reply_only', 'alias_domain', 'own_domain') if k in original
                }
                person.set_profile(state, **{**settings, **fields})
                if regions.region(state['profile']):
                    roster.load_regional(state)
                elif not state['brokers'] or regions.region(original):
                    data = json.loads(registry.BUNDLED_LIST.read_bytes())
                    brokers = registry.usable(data['brokers'])
                    brokers.update(coverage.market_sellers())
                    roster.take(state, brokers)
                    state['lists'] = registry.shipped()
                self.options['names'][key] = label.strip()
                tracker.redraft(state)
                self.save(write_state=state)
        except Exception:
            self.restore()
            raise
