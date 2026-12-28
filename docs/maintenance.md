# TIPS maintenance

Run from the checkout root. Back up before upgrading, replacing a catalog or switching modes. Use one active deployment per runtime database. Never run both startup routines against the same files concurrently.

## Inspect and control services

| Action | Docker | Native |
|---|---|---|
| Status | `docker compose ps` | `systemctl --user status tips tips-web` |
| Follow logs | `docker compose logs -f app` | `journalctl --user -fu tips -u tips-web` |
| Stop | `docker compose stop app` | `systemctl --user stop tips` |
| Start | `docker compose up -d --wait` | `systemctl --user start tips` |
| Apply configuration | `docker compose up -d --force-recreate --wait` | `systemctl --user restart tips` |

Native Nginx is a separate process tied to the `tips` unit. Its PID and generated configuration stay in `.run`. No system-wide Nginx reload is needed. For Docker process status use `docker compose exec app supervisorctl status`.

## Back up and restore

`metadata.sqlite3` holds `data_info`, `file_info` and `tree_info`. Django opens this catalog read-only. `runtime.sqlite3` holds visits, sessions and Django tables. It uses WAL, so copying just the main file during operation may lose committed changes. Use the SQLite backup API. Each database gets an independent snapshot. Avoid catalog changes during backup.

Native example

```bash
.venv/bin/python scripts/backup.py "$HOME/tips-backups/$(date +%Y%m%d-%H%M%S)"
```

Docker example for a running site

```bash
mkdir -p -m 700 "$HOME/tips-backups"
docker compose run --rm --no-deps -v "$HOME/tips-backups:/backup" app \
  python /app/scripts/backup.py "/backup/$(date +%Y%m%d-%H%M%S)"
```

Only use a backup after the command confirms both checks passed. The destination must be new. Store a protected copy off-host with the matching revision, private `.env` and separately backed-up external data. To restore, stop the active deployment and copy the verified snapshot into a fresh local directory. Set `TIPS_SQLITE_DIR` to this directory, check file ownership and set `TIPS_METADATA_PATH` to the restored catalog filename. Start and verify the site before retiring the original directory. Preserve the secret for session continuity.

## Change data or switch deployment

1. Check that the correct external volumes are mounted. A missing mount may look like an empty dataset. Confirm local space and service account access.
2. Back up and stop the active deployment. For a permanent switch, disable the old native unit with `systemctl --user disable tips` or retire the stopped Compose project with `docker compose down` from the correct checkout. Bind-mounted data remains on disk.
3. To update metadata alone, place a complete, self-contained SQLite catalog under a new filename in the SQLite directory and set `TIPS_METADATA_PATH` to that filename. Keep the runtime file in place. A missing custom filename fails startup. A missing default catalog creates empty tables. Existing catalogs undergo column checks only. Supply their indexes separately as part of the release. There is no automatic MySQL import.
4. To switch modes, reuse the same `.env` and data directories. Match `TIPS_UID` and `TIPS_GID` to the new Linux account when moving hosts. Follow the [installation guide](installation.md), skipping configuration generation. Native installation runs migrations. Docker runs them on every normal startup.
5. Verify the homepage, `get_orders` counts, a known public file and the visits endpoint. The stats cache may lag by five minutes. For rollback, stop the new deployment and restore the matching code and pre-upgrade snapshot into a fresh directory.

## Upgrade and test

Record the current revision, back up, stop services and update the checkout to the desired release. For Docker run `docker compose up -d --build --wait`. For native run `bash deploy/native/install.sh`, `systemctl --user daemon-reload` and `systemctl --user start tips`. Relink generated units if the checkout path changes.

Run tests from the root, selecting the relevant block. The SQLite regression script creates temporary databases and synthetic records.

```bash
(cd mysite && ../.venv/bin/python manage.py test && ../.venv/bin/python - < ../docker/test_sqlite.py)
```

```bash
docker compose exec -T app python manage.py test
docker compose exec -T app python - < docker/test_sqlite.py
```

For an unhealthy container, check both Supervisor processes, the allowed loopback host, and write access to the SQLite and temporary directories. For a native startup failure check the journal and run `.venv/bin/python deploy/nginx.py --check`. If the API returns an empty catalog unexpectedly, verify the resolved paths and mount contents before taking further action.
