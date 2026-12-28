# Maintenance

Run commands from the checkout root using the same Python environment and account as Gunicorn. Keep a copy of the deployed revision, private `.env`, external files and matching database backups off the server.

## Existing deployments

The previous [dual deployment release](https://github.com/ShenX-Lab/tips/tree/3fd37fa80b98486b10c25e5147ef7d027d085c3da149abe106fb0692719f12ab) remains in Git history. Preserve its checkout and startup configuration until migration is verified. Prepare a fresh checkout alongside it. Back up and stop the previous instance with its original service manager before switching. Avoid simultaneous writers or two listeners on the same port.

Reuse the original secret and resolve relative data paths against the new checkout. Verify ownership and mount contents. Existing SQLite catalogs and runtime files use the same format. There is no automatic MySQL import. The host Nginx configuration now controls the public address and port. Retire old startup units only after verifying the new installation.

## Backups and recovery

```bash
python scripts/backup.py "$HOME/tips-backups/$(date +%Y%m%d-%H%M%S)"
```

The script creates a new private directory, uses SQLite's online backup API and checks both copies. Use only backups that report success. Each database is snapshotted independently. Avoid catalog changes during backup. Copying just the live runtime file can lose committed changes held in its WAL.

To restore, stop Gunicorn and place the verified snapshot in a fresh local directory. Point `TIPS_SQLITE_DIR` at it, check `TIPS_METADATA_PATH` and run initialization and migrations with the matching release. Verify the site before retiring the previous directory. For a catalog-only update, keep `runtime.sqlite3` in place and select a new, complete catalog filename. Restart the API to reopen database connections.

## Updates

Back up and stop the API before updating a clean checkout. Review dependency changes and use your chosen package manager. With pip and the optional systemd unit, a typical upgrade is

```bash
sudo systemctl stop tips.service
git pull --ff-only
python -m pip install -r requirements.txt
python -m pip check
python backend/manage.py init_sqlite
python backend/manage.py migrate --noinput
sudo systemctl start tips.service
bash scripts/check.sh http://127.0.0.1:8080
```

If the release also changes the frontend, rebuild it from `frontend-source/` with Node.js 22.12+ using `(cd frontend-source && npm ci && npm run build-only)`. This writes the deployable site to `frontend/`. Build on your laptop and upload `frontend/`, or run the same command on the server when Node.js is installed there. The server does not need Node.js at runtime. Upload the frontend from the same release as the backend so the interface and API stay compatible. Static-only frontend updates do not require restarting Gunicorn.

Review each command's result before continuing. For manual startup use the [Gunicorn command](installation.md#gunicorn). Review any changed examples before applying them to host configuration. To roll back, use the previous checkout with a matching backup in a separate directory.

When replacing the protein FASTA, rebuild its bgzip/faidx files and keep `proteins.faa.gz`, `.fai` and `.gzi` together. The service invokes `samtools faidx` per request; verify the configured path and service-account permissions after updating the files.

## Diagnostics

```bash
python backend/manage.py check
(cd backend && python manage.py test)
python scripts/test_sqlite.py
```

The regression script uses temporary databases and synthetic records to check read-only routing, indexed lookups, WAL, concurrent counters and restart persistence. For systemd logs run `journalctl -u tips.service -f`. For HTTP 502 check Gunicorn and the upstream port. For HTTP 403 check Nginx file permissions. Unexpected empty results usually warrant checking the active data paths and mounts. Visit statistics can be cached for five minutes.
