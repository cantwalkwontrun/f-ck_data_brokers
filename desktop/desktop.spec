from pathlib import Path

root = Path(SPECPATH).parent
# Preserve the paths resolved by desktop.system. The three launchers share one
# installation tree, so collect the fonts and their licence once through app.datas.
assets = [(str(root / 'src/fuck_data_brokers/data'), 'fuck_data_brokers/data'),
          (str(root / 'desktop/locales.json'), 'desktop'),
          (str(root / 'desktop/fonts'), 'desktop/fonts'),
          (str(root / 'desktop/icons'), 'desktop/icons'),
          (str(root / 'desktop/licenses'), 'desktop/licenses'),
          (str(root / 'LICENSE'), 'desktop/licenses')]
# Include distribution notices for the authenticated backup implementation.
from importlib.metadata import distribution
for package in ('cryptography', 'cffi','pycparser','typing_extensions'):
    dist = distribution(package)
    for entry in dist.files or ():
        if 'licenses' in entry.parts or entry.name.startswith('LICENSE'):
            assets.append((str(dist.locate_file(entry)), 'desktop/licenses/'+package))
icon = str(root / 'desktop/icons/FDB-Desktop-Dark.ico')
import sys
sys.path.insert(0, str(root / 'src'))
paths = [str(root / 'src'), str(root)]
# The windowed GUI needs Qt. The worker needs console streams for the prompt protocol. Collect
# both executables with a shared set of libraries.
app = Analysis([str(root / 'desktop/boot.py')], pathex=paths, hookspath=[str(root / 'desktop/hooks')], datas=assets,
               excludes=['tkinter', 'unittest', 'PySide6.QtWebEngineCore'])
worker = Analysis([str(root / 'desktop/runner.py')], pathex=paths, hookspath=[str(root / 'desktop/hooks')], excludes=['tkinter', 'PySide6'])
demo = Analysis([str(root / 'desktop/demo_boot.py')], pathex=paths, hookspath=[str(root / 'desktop/hooks')],
                excludes=['tkinter', 'unittest', 'PySide6.QtWebEngineCore'])
for build in (app, worker, demo):
    assert any(item[0] == 'fuck_data_brokers.cli' for item in build.pure), 'Missing FDB package'
ui = EXE(PYZ(app.pure), app.scripts, [], exclude_binaries=True, name='FDB Desktop', console=False, icon=icon, upx=False)
cli = EXE(PYZ(worker.pure), worker.scripts, [], exclude_binaries=True, name='FDB Worker', console=True, icon=icon, upx=False)
tour = EXE(PYZ(demo.pure), demo.scripts, [], exclude_binaries=True, name='FDB Demo', console=False, icon=icon, upx=False)
bundle = COLLECT(ui, cli, tour, demo.binaries, demo.datas, app.binaries, worker.binaries, app.datas, worker.datas, upx=False, name='FDB Desktop')
