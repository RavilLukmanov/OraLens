"""Run from the root of a clean checkout on the target OS."""
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile

version = Path('VERSION').read_text(encoding='ascii').strip()
if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+(?:-dev|-rc\.[1-9][0-9]*)?', version):
    sys.exit('Invalid VERSION')

target = sys.argv[1]
supported = {'macOS-arm64': ('Darwin', 'arm64'), 'Windows-x64': ('Windows', 'amd64')}
if (platform.system(), platform.machine().lower()) != supported[target]:
    sys.exit('Build host does not match target')

run = subprocess.check_call
run([sys.executable, '-m', 'PyInstaller', '--clean', '--noconfirm',
     '--name', 'OraLens', '--onedir', '--paths', '.',
     '--add-data', 'desktop.html:.', '--add-data', 'core/columns.csv:core',
     '--add-data', 'core/not_in.sql:core', '--add-data', 'core/dependencies.sql:core', 'packaging/launch.py'])
folder = Path('dist/OraLens')
for name in ['LICENSE', 'DESKTOP.md', 'RELEASE.md']:
    shutil.copy(name, folder)
archive = Path(f'OraLens-{version}-' + target + '.zip').resolve()
with tempfile.TemporaryDirectory() as tmp:
    if sys.platform == 'darwin':
        run(['ditto', '-c', '-k', '--keepParent', folder, archive])
        run(['ditto', '-x', '-k', archive, tmp])
    else:
        shutil.make_archive(str(archive)[:-4], 'zip', 'dist', 'OraLens')
        shutil.unpack_archive(archive, tmp)
    binary = 'OraLens.exe' if sys.platform == 'win32' else 'OraLens'
    run([Path(tmp) / 'OraLens' / binary, '--self-test'], cwd=tmp, timeout=90)
