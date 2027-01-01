"""Paths and per-user startup integration."""

import os
import re
import subprocess
import sys
from pathlib import Path

from fuck_data_brokers import errors, storage

ROOT = Path(__file__).resolve().parents[1]
LAUNCH = ROOT / 'fdb_desktop.pyw'
ICON = ROOT / 'desktop' / 'icons'
PROJECT = 'https://github.com/gary23w/f-ck_data_brokers'


# Startup receives the shared desktop home. Passing the active profile directory here would
# create a second profile registry at the next login.
def login(enabled, base):
    """Set or remove the current user's startup entry for the shared home."""
    if storage.protection and base == storage.protection.root:
        base = base.parent
    exe = Path(sys.executable)
    if sys.platform == 'win32':
        import winreg

        with winreg.CreateKey(
            winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Run'
        ) as key:
            if enabled:
                cmd = subprocess.list2cmdline(
                    (
                        [str(exe)]
                        if getattr(sys, 'frozen', False)
                        else [str(exe.with_name('pythonw.exe')), str(LAUNCH)]
                    )
                    + ['--home', str(base)]
                )
                winreg.SetValueEx(key, 'FDBDesktop', 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(key, 'FDBDesktop')
                except FileNotFoundError:
                    pass
        return
    if sys.platform == 'darwin':
        import plistlib

        path = Path.home() / 'Library/LaunchAgents/org.fdb.desktop.plist'
        payload = plistlib.dumps(
            dict(
                Label='org.fdb.desktop',
                ProgramArguments=[str(exe), str(LAUNCH), '--home', str(base)],
                RunAtLoad=True,
            )
        )
    else:
        path = Path(os.getenv('XDG_CONFIG_HOME') or Path.home() / '.config') / 'autostart/fdb-desktop.desktop'
        args = [str(exe), str(LAUNCH), '--home', str(base)]
        if any(re.search(r'["$\\%\x60\n\r]', arg) for arg in args):
            raise errors.Oops('This path cannot be used in a login shortcut.')
        cmd = ' '.join('"' + arg + '"' for arg in args)
        payload = ('[Desktop Entry]\nType=Application\nName=FDB Desktop\nExec=' + cmd + '\n').encode()
    if enabled:
        path.parent.mkdir(parents=True, exist_ok=True)
        with storage.private_output(path, startup_entry=True) as out:
            out.write(payload)
    else:
        path.unlink(missing_ok=True)
