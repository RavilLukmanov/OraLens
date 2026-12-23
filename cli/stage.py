"""Prepare the public CLI package in a new directory."""
from pathlib import Path
import shutil
import sys

root = Path(__file__).resolve().parents[1]
dest = Path(sys.argv[1])
dest.mkdir()
package = dest / 'oralens'
package.mkdir()
(package / '__init__.py').touch()
for name in ('aliases constraints dml dynamic_sql logic_tree metadata '
             'oracle_lexer oralens outer_join performance plsql query_tree').split():
    shutil.copyfile(root / 'core' / (name + '.py'), package / (name + '.py'))
for name in ('LICENSE', 'VERSION'):
    shutil.copyfile(root / name, dest / name)
for name in ('setup.py', 'README.md', 'pyproject.toml', 'MANIFEST.in'):
    shutil.copyfile(root / 'cli' / name, dest / name)
