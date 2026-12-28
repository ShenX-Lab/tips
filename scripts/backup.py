"""Copy each SQLite database to a new private directory using SQLite backup."""
import argparse
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'mysite'))
from mysite.settings import METADATA_PATH, SQLITE_DIR

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('destination', type=Path)
dest = parser.parse_args().destination.resolve()
dest.mkdir(mode=0o700, parents=True, exist_ok=False)
for path in (METADATA_PATH, SQLITE_DIR / 'runtime.sqlite3'):
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as source:
        with closing(sqlite3.connect(dest / path.name)) as target:
            source.backup(target)
            if target.execute('PRAGMA quick_check').fetchall() != [('ok',)]:
                raise RuntimeError(f'Backup verification failed for {path.name}')
print(f'Both SQLite backups verified in {dest}')
