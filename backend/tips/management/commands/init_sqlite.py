from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connections, models

from tips.models import DataInfo, FileInfo, TreeInfo


class Command(BaseCommand):
    help = 'Prepare local SQLite files without modifying existing metadata.'

    def handle(self, **options):
        if 'metadata' not in connections or connections['default'].vendor != 'sqlite':
            raise CommandError('SQLite settings required')
        settings.TIPS_TEMP_DIR.mkdir(parents=True, exist_ok=True)
        settings.SQLITE_DIR.mkdir(parents=True, exist_ok=True)
        path = settings.METADATA_PATH
        tables = (DataInfo, FileInfo, TreeInfo)
        if not path.exists():
            if path != settings.SQLITE_DIR / 'metadata.sqlite3':
                raise CommandError(f'Configured metadata file is missing: {path}')
            # Reserve a new file exclusively. Never open a supplied database for writing.
            path.touch(exist_ok=False)
            writer = connections['metadata'].copy()
            writer.settings_dict['NAME'] = str(path)
            try:
                with writer.schema_editor() as editor:
                    for model in tables:
                        editor.create_model(model)
                        # Django skips automatic indexes for managed=False models.
                        for index in model._meta.indexes:
                            editor.add_index(model, index)
                    for field in ('basename', 'orders', 'species', 'tax_id'):
                        editor.add_index(DataInfo, models.Index(fields=[field], name=f'idx_data_{field}'))
            finally:
                writer.close()
            self.stdout.write('Created empty metadata.sqlite3')

        with connections['metadata'].cursor() as cursor:
            for model in tables:
                columns = ', '.join('m."%s"' % f.column for f in model._meta.concrete_fields)
                cursor.execute(f'SELECT {columns} FROM "{model._meta.db_table}" m LIMIT 0')

        with connections['default'].cursor() as cursor:
            cursor.execute('PRAGMA journal_mode=WAL')
            if cursor.fetchone()[0].lower() != 'wal':
                raise CommandError('WAL unavailable. Use a local writable filesystem.')
        self.stdout.write('SQLite ready: metadata read-only, runtime WAL')
