from pathlib import Path
from setuptools import setup

setup(name='oralens', version=Path('VERSION').read_text().strip(),
      description='Offline static review for Oracle SQL and PL/SQL',
      long_description=Path('README.md').read_text(encoding='utf-8'),
      long_description_content_type='text/markdown',
      url='https://github.com/RavilLukmanov/OraLens',
      license='Apache-2.0', python_requires='>=3.9',
      packages=['oralens'], extras_require={'xlsx': ['openpyxl>=3.1,<4']},
      entry_points={'console_scripts': ['oralens=oralens.oralens:main']})
