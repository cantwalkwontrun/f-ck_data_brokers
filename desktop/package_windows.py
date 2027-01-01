"""Build a per-user MSI and portable ZIP from a fresh PyInstaller directory (Python 3.10)."""

import argparse
import msilib as m
import os
import subprocess
import sys
import tempfile
import zipfile
from importlib.metadata import version
from msilib import schema, sequence
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def guid(value: str) -> str:
    """Derive repeatable Windows Installer IDs from component paths or versions."""
    return '{' + str(uuid5(NAMESPACE_URL, 'fdb-desktop/' + value)).upper() + '}'


def installer(source: Path, output: Path) -> None:
    """Write the per-user MSI and its embedded cabinet."""
    from desktop import DESKTOP_VERSION

    release = '.'.join(map(str, DESKTOP_VERSION))
    db = m.init_database(
        str(output), schema, 'FDB Desktop', guid(release), release, 'FDB Desktop contributors'
    )
    for table in sequence.tables:
        m.add_data(db, table, [item for item in getattr(sequence, table) if item[2] > 0])
    m.add_data(
        db, 'Property', [('UpgradeCode', guid('upgrade')), ('ARPNOMODIFY', '1'), ('INSTALLLEVEL', '1')]
    )
    cab = m.CAB('fdb.cab')
    feature = m.Feature(db, 'Desktop', 'FDB Desktop', 'Privacy request manager', 1)
    feature.set_current()
    base = m.Directory(db, cab, None, str(source), 'TARGETDIR', 'SourceDir')
    local = m.Directory(db, cab, base, '', 'LocalAppDataFolder', '.')
    m.Directory(db, cab, base, '', 'ProgramMenuFolder', '.')
    app = m.Directory(db, cab, local, '', 'INSTALLDIR', 'FDBAPP|FDB Desktop')

    def fill(folder, directory, database):
        """Walk the staged tree in a stable order and register each file with the installer."""
        for file in sorted(folder.iterdir()):
            if file.is_symlink():
                raise ValueError('Unexpected link in build output')
            if file.is_dir():
                child = m.Directory(
                    database,
                    cab,
                    directory,
                    file.name,
                    'Dir_' + file.name,
                    directory.make_short(file.name) + '|' + file.name,
                )
                fill(file, child, database)
            else:
                rel = file.relative_to(source).as_posix()
                ident = 'C' + str(cab.index)
                directory.start_component(ident, feature, 0, file.name, guid(rel))
                key = directory.add_file(file.name)
                if rel == 'FDB Desktop.exe':
                    m.add_data(
                        database,
                        'Shortcut',
                        [
                            (
                                'FDBStart',
                                'ProgramMenuFolder',
                                'FDBAPP|FDB Desktop',
                                ident,
                                '[#' + key + ']',
                                None,
                                'Manage privacy requests',
                                None,
                                None,
                                None,
                                1,
                                'INSTALLDIR',
                            )
                        ],
                    )

    fill(source, app, db)
    cab.commit(db)
    db.Commit()


def build(out: Path) -> None:
    """Assemble both editions from the same temporary build directory."""
    if not m.AMD64 or sys.version_info[:2] != (3, 10) or version('PySide6-Essentials') != '6.10.3':
        raise RuntimeError(
            'Use the Python 3.10 and Qt 6.10.3 environment described in the distribution notices.'
        )
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    work = out / 'work'
    work.mkdir(exist_ok=True)
    if work.resolve() != work:
        raise ValueError('Choose a build folder without links')
    with tempfile.TemporaryDirectory(dir=work, prefix='build-') as name:
        stage = Path(name)
        env = dict(
            os.environ,
            PYINSTALLER_CONFIG_DIR=str(stage / 'config'),
            PYTHONPATH=str(ROOT / 'src'),
            PYTHONDONTWRITEBYTECODE='1',
        )
        subprocess.run(
            [
                sys.executable,
                '-B',
                '-m',
                'PyInstaller',
                '--log-level',
                'WARN',
                '--distpath',
                str(stage / 'dist'),
                '--workpath',
                str(stage / 'obj'),
                str(ROOT / 'desktop/desktop.spec'),
            ],
            cwd=ROOT / 'src',
            env=env,
            check=True,
        )
        source = stage / 'dist/FDB Desktop'
        for doc in ['README.md', 'policy.md', 'desktop/Getting started.txt']:
            (source / Path(doc).name).write_bytes((ROOT / doc).read_bytes())
        msi = stage / 'FDB-Desktop-Setup-x64.msi'
        licence = Path(sys.base_prefix) / 'LICENSE.txt'
        (source / '_internal/desktop/licenses/Python.txt').write_bytes(licence.read_bytes())
        installer(source, msi)
        archive = stage / 'FDB-Desktop-Portable-x64.zip'
        with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for file in source.rglob('*'):
                if file.is_file():
                    z.write(file, file.relative_to(source.parent))
            # Add the mode marker to the ZIP alone. Its presence beside the executable selects
            # the data location and disables credential persistence.
            z.writestr(
                'FDB Desktop/portable.flag', 'Keep this file beside FDB Desktop.exe for portable storage.\n'
            )
        # Finish both packages before replacing either deliverable. Each replacement
        # is a separate operation, so verify the pair if Windows locks an output.
        for file in [msi, archive]:
            print(file.name, file.stat().st_size, flush=True)
            file.replace(out / file.name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    build(parser.parse_args().output)
