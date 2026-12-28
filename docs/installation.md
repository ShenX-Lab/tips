# Installation and configuration

Run commands from the repository root as the account that will own the data. Use a dedicated checkout. Both modes default to `127.0.0.1:8080`. If that port is busy, set `WEB_PORT` in `.env` before starting. Do not point a fresh installation at your only copy of existing data.

## Docker

Use Linux amd64 with AVX2 and Docker Compose 2.20 or newer. The build needs network access to the Ubuntu and Node base images, apt, PyPI, npm and third-party binary downloads. The runtime uses Ubuntu 24.04 and Python 3.12. Node is confined to the build stage. Supervisor manages Gunicorn and Nginx.

```bash
bash scripts/configure.sh
docker compose config --quiet
docker compose up -d --build --wait
docker compose exec app supervisorctl status
```

The setup script generates a secret, records your numeric UID and GID and prepares default directories. It refuses to overwrite `.env`. For custom paths, create directories with the appropriate ownership first. Keep the SQLite and temporary directories writable by this UID. Files and reference data are mounted read-only. Use `docker compose exec app bash` for a running container or `docker compose run --rm --no-deps app bash` for a maintenance shell that skips startup. Changes inside the image layer disappear on recreation. Edit the checkout and rebuild to keep code changes.

## Native Linux

Target Ubuntu 24.04 with systemd. The following optional installation commands change system packages. Check existing web services first because the distribution Nginx package may start a default site on port 80.

```bash
sudo apt-get update
sudo apt-get install python3.12-venv nginx openssl curl libgomp1
```

Install Node 22.12+ with npm using your preferred Node distribution. Verify `node -v` and `npm -v`. The optional external programs `mmseqs`, `foldseek` and `blastdbcmd` must be available to the service for the corresponding data features. Use compatible builds in `/usr/local/bin`, `/usr/bin` or `~/.local/bin`. The base website can start without them.

```bash
bash scripts/configure.sh
# Edit .env if needed, then install in this checkout.
bash deploy/native/install.sh
systemd-analyze --user verify .run/tips.service .run/tips-web.service
systemctl --user link "$PWD/.run/tips-web.service" "$PWD/.run/tips.service"
systemctl --user daemon-reload
systemctl --user enable --now tips.service
systemctl --user status tips.service tips-web.service
```

Use a checkout path without spaces or special characters. Set `PYTHON_BIN` to select a different Python 3.12 executable with venv support. The installer creates `.venv`, refreshes `frontend/node_modules` with `npm ci`, rebuilds `frontend/dist`, checks Nginx, prepares SQLite, applies migrations and generates units in `.run`. It never enables services itself. The units refer to this absolute checkout path. If a unit name is already taken, resolve the conflict before linking. For startup without an active login, ask the administrator to enable lingering for the service account with `sudo loginctl enable-linger "$USER"`.

For a foreground test without systemd, run these in separate terminals from the root after installation. Leave the systemd units stopped.

```bash
.venv/bin/gunicorn -c deploy/gunicorn.conf.py mysite.wsgi:application
.venv/bin/python deploy/nginx.py
```

## Shared configuration

Use plain values in `.env` without shell expansion. Keep `DJANGO_DEBUG=0`. Set `DJANGO_ALLOWED_HOSTS` to comma-separated hostnames without schemes or ports, retaining `127.0.0.1` for health checks. `WEB_BIND` takes an IPv4 address. Keep the default loopback binding and put TLS and access controls at a trusted reverse proxy for public use. `API_PORT` selects the native loopback port. Docker uses internal ports 8080 and 8000. Never expose Gunicorn directly with `TIPS_TRUST_PROXY=1`. The bundled proxy replaces `X-Real-IP` with its peer address. A further proxy requires a trusted real-IP configuration for accurate statistics.

| Host setting | Default | Contents |
|---|---|---|
| `TIPS_SQLITE_DIR` | `./database` | Local writable SQLite directory. Avoid NFS and other network filesystems. |
| `TIPS_DATA_DIR` | `./data/files` | Public `media/` and `tips_data/`, private `Data/Structure/` and optional `geoip/dbip-city-lite.mmdb` |
| `TIPS_DB_DIR` | `./data/reference` | External reference directories listed in `.env.example` |
| `TIPS_TEMP_DIR` | `./temp` | Private writable scratch space |

Host paths may be absolute or relative to the checkout. Use relative paths for all nested settings so they resolve inside the same mounts. `TIPS_METADATA_PATH` is relative to the SQLite directory. `STRUCTURE_DIR` and `TIPS_GEOIP_DB` are relative to the files directory. `MMSEQS_DB_DIR`, `FOLDSEEK_DB_DIR` and `BLAST_DB` are relative to the reference directory. Each `*_ALL` is relative to its tool directory. Only publish intended public files under `media/` and `tips_data/`. Missing downloads return HTTP 404.

## Check the site

```bash
bash scripts/check.sh http://127.0.0.1:8080
```

An empty catalog should return `count_all` equal to zero. Local visits are ignored by default. Missing GeoIP data yields unknown locations. Frontend labels and download listings may describe the published dataset even on an empty site.

For development after installation, run `.venv/bin/python mysite/manage.py runserver 127.0.0.1:8000` with `TIPS_TRUST_PROXY=0` and `npm --prefix frontend run dev` in another terminal. Vite proxies API calls to loopback. For public file routes, point `VITE_API_TARGET` at a running TIPS Nginx instance instead.
