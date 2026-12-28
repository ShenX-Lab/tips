"""Run from the checkout with python scripts/test_sqlite.py."""
import os
import secrets
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory


def main(root):
    os.environ.update(
        DJANGO_SETTINGS_MODULE='mysite.settings', DJANGO_SECRET_KEY=secrets.token_hex(32),
        TIPS_TEMP_DIR=str(root / 'temp'), TIPS_METADATA_PATH='metadata.sqlite3',
        TIPS_SQLITE_DIR=str(root), TIPS_STATS_ENABLED='1',
        TIPS_STATS_ALLOW_LOCAL='1', DJANGO_ALLOWED_HOSTS='testserver',
        TIPS_GEOIP_DB=str(root / 'missing.mmdb'),
    )

    def start():
        for args in (['init_sqlite'], ['migrate', '--noinput', '--verbosity', '0']):
            subprocess.run([sys.executable, 'manage.py', *args], check=True)

    start()
    import django
    django.setup()
    from django.db import OperationalError, connections
    from django.test import Client
    from tips.models import DataInfo

    db = sqlite3.connect(root / 'metadata.sqlite3')
    with db:
        db.execute('INSERT INTO data_info (tips_id, orders, species, tax_id, basename, description, display) '
                   "VALUES ('TEST1','Group A','Example','1','sample','demo',1)")
        plan = db.execute("EXPLAIN QUERY PLAN SELECT * FROM data_info WHERE basename='sample'")
        assert 'idx_data_basename' in str(plan.fetchall())
    db.close()
    client = Client()
    assert client.post('/tips_api/get_orders/').json()['count_all'] == 1
    assert client.get('/tips_api/query_by_id/?id=TEST1').json()['description'] == 'demo'
    assert client.get('/tips_api/get_file_info/').json() == []
    try:
        DataInfo.objects.filter(pk='TEST1').update(description='forbidden')
    except OperationalError as exc:
        assert 'readonly' in str(exc).lower(), exc
    else:
        raise AssertionError('Metadata accepted a write')

    def visit(_):
        try:
            assert Client().post('/tips_api/visit/', HTTP_USER_AGENT='Mozilla/5.0').status_code == 204
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(visit, range(40)))
    assert client.get('/tips_api/stats/visits/?days=0').json()['total_views'] == 40
    connections.close_all()
    start()
    assert DataInfo.objects.get(pk='TEST1').description == 'demo'
    assert 'data_info' not in connections['default'].introspection.table_names()
    assert 'visit_daily' not in connections['metadata'].introspection.table_names()
    with connections['default'].cursor() as cursor:
        assert cursor.execute('PRAGMA journal_mode').fetchone() == ('wal',)
        assert cursor.execute('SELECT SUM(page_views) FROM visit_daily').fetchone() == (40,)
    connections.close_all()
    print('OK: metadata read-only, indexed lookup, WAL, 40/40 visits, restart')


if __name__ == '__main__':
    backend = Path(__file__).resolve().parents[1] / 'mysite'
    os.chdir(backend)
    sys.path.insert(0, str(backend))
    with TemporaryDirectory() as tmp:
        main(Path(tmp))
