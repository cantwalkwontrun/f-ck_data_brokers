"""Install the Linux or macOS preview for one user without changing system Python."""

from __future__ import annotations

import os
import plistlib
import shlex
import shutil
import subprocess
import sys
import venv
from pathlib import Path, PurePath

SOURCE = Path(__file__).resolve().parents[1]


def locations(home: Path, mac: bool) -> tuple[Path, Path]:
    """Keep the runtime separate from the user's private FDB home."""
    if mac:
        return home / 'Library/Application Support/FDB Desktop', home / 'Applications/FDB Desktop.app'
    data = Path(os.environ.get('XDG_DATA_HOME') or home / '.local/share')
    if not data.is_absolute():
        raise ValueError('XDG_DATA_HOME must be absolute.')
    return data / 'fdb-desktop', data / 'applications/fdb-desktop.desktop'


def launcher(target: Path, runtime: PurePath, mac: bool) -> None:
    """Use a fixed argv. The launcher never receives profile details or passwords."""
    python = runtime / 'env/bin/python'
    script = runtime / 'fdb_desktop.pyw'
    target.parent.mkdir(parents=True, exist_ok=True)
    if mac:
        target.mkdir()
        contents = target / 'Contents'
        (contents / 'MacOS').mkdir(parents=True)
        program = contents / 'MacOS/FDB'
        program.write_text(
            '#!/bin/sh\nexec ' + shlex.join([str(python), str(script)]) + ' "$@"\n', encoding='utf8'
        )
        program.chmod(0o755)
        info = dict(
            CFBundleName='FDB Desktop',
            CFBundleExecutable='FDB',
            CFBundleIdentifier='org.fdb.desktop',
            CFBundlePackageType='APPL',
        )
        (contents / 'Info.plist').write_bytes(plistlib.dumps(info))
    else:
        # Desktop Exec has two escaping layers and percent field expansion.
        # Reject ambiguous paths instead of interpreting them as launch arguments.
        if any(char in str(runtime) for char in '"\n\r$%\x60\\'):
            raise ValueError('Choose a Linux data directory without special characters.')
        icon = runtime / 'desktop/icons/FDB-Desktop-Dark-96px.png'
        with target.open('x', encoding='utf8') as out:
            out.write('[Desktop Entry]\nType=Application\nName=FDB Desktop\nTerminal=false\n')
            out.write(f'Exec="{python}" "{script}"\nIcon={icon}\nCategories=Utility;\n')


def install() -> None:
    """Copy runtime files only. Never package an existing Data folder or development environment."""
    if not (sys.platform.startswith('linux') or sys.platform == 'darwin'):
        raise SystemExit('Use the Windows MSI on Windows.')
    if sys.version_info < (3, 10) or getattr(os, 'geteuid')() == 0:
        raise SystemExit('Run as an ordinary user with Python 3.10 or later.')
    mac = sys.platform == 'darwin'
    runtime, target = locations(Path.home(), mac)
    if any(p.exists() or p.is_symlink() for p in (runtime, target)):
        raise SystemExit(f'Installation already exists. Check {runtime} and {target} before reinstalling.')
    runtime.mkdir(mode=0o700, parents=True)
    try:
        for name in ('fdb_desktop.pyw', 'fuck_data_brokers.py', 'LICENSE', 'README.md', 'policy.md'):
            shutil.copyfile(SOURCE / name, runtime / name)
        for name in ('src/fuck_data_brokers', 'desktop'):
            shutil.copytree(
                SOURCE / name, runtime / name, ignore=shutil.ignore_patterns('__pycache__', '*.pyc', 'Data')
            )
        venv.create(runtime / 'env', with_pip=True)
        python = runtime / 'env/bin/python'
        subprocess.run(
            [
                str(python),
                '-m',
                'pip',
                'install',
                '--only-binary=:all:',
                '-r',
                str(runtime / 'desktop/requirements.txt'),
            ],
            check=True,
        )
        # Verify Qt and the core in the installed tree before registering a launcher.
        subprocess.run(
            [str(python), '-c', 'import sys; sys.path.insert(0, "src"); import desktop.app'],
            cwd=runtime,
            check=True,
        )
        launcher(target, runtime, mac)
    except Exception:
        print(f'Install incomplete. Check {runtime} and {target} before retrying.', file=sys.stderr)
        raise
    print(
        f'Installed {target}\nPreview: '
        + shlex.join([str(python), str(runtime / 'fdb_desktop.pyw'), '--demo'])
    )


if __name__ == '__main__':
    install()
