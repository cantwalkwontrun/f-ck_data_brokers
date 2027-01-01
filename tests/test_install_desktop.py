"""Check both per-user launchers without touching real application directories."""

import importlib.util
import os
import plistlib
import shlex
import tempfile
import unittest
from pathlib import Path, PurePosixPath
from unittest.mock import patch



@unittest.skipUnless(importlib.util.find_spec('desktop'), 'desktop is optional in the CLI archive')
class LauncherTests(unittest.TestCase):
    def test_mac_bundle_with_spaces_and_apostrophe(self):
        from desktop.install import launcher, locations

        with tempfile.TemporaryDirectory() as tmp:
            runtime, target = locations(Path(tmp) / "Reviewer One's", True)
            launcher(target, runtime, True)
            contents = target / 'Contents'
            info = plistlib.loads((contents / 'Info.plist').read_bytes())
            program = contents / 'MacOS' / info['CFBundleExecutable']
            argv = shlex.split(program.read_text(encoding='utf8').splitlines()[1])
            self.assertEqual(argv, ['exec', str(runtime / 'env/bin/python'),
                                    str(runtime / 'fdb_desktop.pyw'), '$@'])
            with self.assertRaises(FileExistsError):
                launcher(target, runtime, True)

    def test_linux_xdg_and_no_overwrite(self):
        from desktop.install import launcher, locations

        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, XDG_DATA_HOME=tmp):
            runtime, target = locations(Path(tmp), False)
            self.assertEqual(target, Path(tmp) / 'applications/fdb-desktop.desktop')
            # Exercise freedesktop paths even when the test runner uses Windows.
            runtime = PurePosixPath('/opt/FDB Test')
            with self.assertRaises(ValueError):
                launcher(target, PurePosixPath('/opt/%f'), False)
            launcher(target, runtime, False)
            before = target.read_text(encoding='utf8')
            self.assertIn('Exec="/opt/FDB Test/env/bin/python" "/opt/FDB Test/fdb_desktop.pyw"', before)
            with self.assertRaises(FileExistsError):
                launcher(target, runtime, False)
            self.assertEqual(before, target.read_text(encoding='utf8'))
