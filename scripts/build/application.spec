"""Shared collection policy for portable and single-file Windows builds."""
from pathlib import Path
import os
import sys
from PyInstaller.config import CONF
root = Path(SPECPATH).parents[1]
macos = sys.platform == 'darwin'
single = os.environ.get('YT_DW_ONEFILE') == '1'
datas = [(str(root/'assets/ui'), 'ui'), (str(root/'assets/tokens.css'), '.')]
if sys.platform == 'win32':
    work = Path(CONF['workpath'])
    updater = Analysis([str(root/'scripts/build/update_helper.py')], pathex=[str(root/'src')],
                       binaries=[], datas=[], hiddenimports=[], hookspath=[], runtime_hooks=[],
                       excludes=['PySide6', 'unittest'], noarchive=False)
    updater_exe = EXE(PYZ(updater.pure, name=str(work/'updater.pyz')),
                      updater.scripts, updater.binaries, updater.datas, [],
                      name=str(work/'YT-DW-Updater.exe'), console=False,
                      debug=False, upx=False, strip=False)
    datas.append((updater_exe.name, '.'))
if macos:
    datas += [(str(root/'vendor/macos/arm64/tools'), 'tools'),
              (str(root/'THIRD_PARTY.md'), '.'), (str(root/'vendor/macos-dependencies.json'), '.')]
if single:
    datas += [(str(root/'dist/YT-DW/tools'), 'tools'), (str(root/'THIRD_PARTY.md'), '.')]
a = Analysis([str(root/'run.py')], pathex=[str(root/'src')], binaries=[], datas=datas,
             hiddenimports=[], hookspath=[], hooksconfig={}, runtime_hooks=[],
             excludes=['tkinter', 'unittest', 'PySide6.QtQuick', 'PySide6.QtQml',
                       'PySide6.QtPdf', 'PySide6.QtPdfWidgets', 'PySide6.Qt3DCore'],
             noarchive=False)
# Keep WebEngine's native dependencies and software rendering fallback.
# Remove QML UI payloads and debug symbols that this QWidget application never loads.
def needed(entry):
    name = entry[0].replace('\\', '/').lower()
    return not ('/qml/' in name or name.endswith('.debug.pak') or
                name.endswith('.preview.html'))
a.datas = [item for item in a.datas if needed(item)]
if single:
    # Dependency discovery also copies FFmpeg's shared DLLs to the archive root.
    # Its executables load the complete copy alongside them under tools/.
    tool_dlls = {p.name.lower() for p in (root/'vendor/tools').glob('*.dll')}
    a.binaries = [item for item in a.binaries if item[0].lower() not in tool_dlls]
pyz = PYZ(a.pure)
kwargs = dict(name='YT-DW', debug=False, bootloader_ignore_signals=False,
              strip=False, upx=False, console=False,
              icon=str(root/'build/macos-icon.icns' if macos else root/'assets/ui/app.ico'))
if macos:
    kwargs['target_arch'] = 'arm64'
else:
    kwargs.update(manifest=str(root/'scripts/build/app.manifest'), version=str(root/'scripts/build/version-info.txt'))
if single:
    exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], **kwargs)
else:
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, **kwargs)
    coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='YT-DW')
    if macos:
        app = BUNDLE(coll, name='YT-DW.app', icon=str(root/'build/macos-icon.icns'),
                     bundle_identifier='com.upskill.yt-dw',
                     info_plist={'CFBundleShortVersionString': '3.3.1', 'CFBundleVersion': '3.3.1',
                                 'LSMinimumSystemVersion': '13.0', 'NSHighResolutionCapable': True,
                                 'NSHumanReadableCopyright': 'YT-DW and bundled third-party licenses'})
