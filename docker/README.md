# TIPS with Docker Compose

Use the [source installation guide](../docs/installation.md#docker) and [maintenance guide](../docs/maintenance.md). Run Compose from the project root. The default project is `tips-sqlite` and contains a single `app` service. `compose.sqlite.yaml` is a compatibility alias for this same project.

The old `init.sql` belongs to archived MySQL releases. Current deployments use Django's `init_sqlite` and `migrate` commands. Never load the historical SQL dump into SQLite.
