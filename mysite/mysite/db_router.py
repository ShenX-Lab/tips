class MetadataRouter:
    def db_for_read(self, model, **hints):
        return 'metadata' if model._meta.app_label == 'tips' else 'default'

    # Route accidental writes to the read-only connection too, so they fail closed.
    db_for_write = db_for_read

    def allow_migrate(self, db, app_label, **hints):
        return db == 'default' and app_label != 'tips'
