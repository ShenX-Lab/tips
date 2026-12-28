# Installation and configuration

Start in the checkout root on Linux. Run application commands as the account that will own the SQLite files. The examples use `python` for your selected interpreter. Substitute its executable path if necessary. TIPS does not create an environment or install operating system packages.

## Prerequisites

| Software | Use |
|---|---|
| Python 3.15.3 with pip and SQLite 3.31+ | Django, Gunicorn and database tools |
| Nginx | Serve the frontend, public files and API |
| Bash, OpenSSL and curl | Configuration and HTTP checks |
| Node.js 22.12+ and npm | Optional: build the Vue frontend; needed on the server only when building there; not needed to serve it |
| MMseqs2, Foldseek, samtools and bgzip | Optional data features require the corresponding software and reference data |

Use an interpreter where your account can install packages. On a distribution with an externally managed Python, use the distribution's supported package workflow or another environment you manage. Leave system package protections enabled.

```bash
python -c 'import sys, sqlite3; print(sys.executable, sys.version, sqlite3.sqlite_version)'
python -m pip install -r requirements.txt
python -m pip check
bash scripts/configure.sh
```

The helper creates a private `.env` with a random key, replaces `/opt/tips` with the checkout path, and prepares default directories. It refuses to overwrite an existing configuration. Alternatively, copy `.env.example` to `.env`, restrict it to the application account and supply a unique `DJANGO_SECRET_KEY`. Keep this key stable across upgrades. Environment variables take precedence over `.env`.

## Data paths

Check mounts and edit `.env` before initialization. Use absolute paths in `.env` for clarity. The template uses `/opt/tips`; `configure.sh` replaces that prefix with the checkout path when creating `.env`. Edit the values to place data on another disk. Keep private files outside the frontend and public download directories.

| Variable | Example | Purpose |
|---|---|---|
| `TIPS_SQLITE_DIR` | `/opt/tips/database` | Writable local disk for SQLite and its WAL files. Avoid network filesystems. |
| `TIPS_DATA_DIR` | `/opt/tips/data/files` | Public `media/` and `tips_data/`, private structures and optional GeoIP file |
| `TIPS_DB_DIR` | `/opt/tips/data/reference` | External reference files |
| `TIPS_TEMP_DIR` | `/opt/tips/temp` | Writable private scratch space |

The template uses absolute paths for these top-level directories. Nested paths normally do not need to appear in `.env`; they default to `metadata.sqlite3` under `TIPS_SQLITE_DIR`; `Data/Structure` and `geoip/dbip-city-lite.mmdb` under `TIPS_DATA_DIR`; `mmseqs_db` and `foldseek_db` under `TIPS_DB_DIR`; `All_70pLDDT_db/all_70pLDDT` under each tool directory; and `proteins.faa.gz` under `TIPS_DB_DIR`. Override a nested value with an absolute path only when needed. See the [example settings](../.env.example). Missing GeoIP data yields unknown locations. Local visits are ignored by default.

```bash
python backend/manage.py init_sqlite
python backend/manage.py migrate --noinput
python backend/manage.py check
```

A missing default catalog creates empty indexed tables. A missing custom filename stops initialization. Existing metadata is checked for required columns and opened read-only. Migrations apply to `runtime.sqlite3`.

For sequence downloads, prepare a bgzip-compressed protein FASTA and its faidx index:

```bash
bgzip proteins.faa
samtools faidx proteins.faa.gz
```

Place `proteins.faa.gz`, `proteins.faa.gz.fai` and `proteins.faa.gz.gzi` in the reference directory. By default `TIPS_PROTEIN_FASTA` resolves to `proteins.faa.gz` under `TIPS_DB_DIR`; set it to an absolute path only if the file is elsewhere, for example `/opt/tips/data/reference/proteins.faa.gz`. FASTA record names must exactly match `tips_id` values and be unique. `samtools` must be available on the service account's `PATH`; `bgzip` is only needed when preparing the file. A missing FASTA or index returns HTTP 503 for sequence downloads.

## Frontend

The Vue source lives in `frontend-source/`. The build writes the deployable static site to `frontend/`; the server only needs that directory. Building requires Node.js 22.12+ and npm, but serving the files does not.

On a build machine, from the checkout:

```bash
(cd frontend-source && npm ci && npm run build)
# The default base path is /tips/. Set VITE_BASE=/ to serve at the site root.
```

This writes `frontend/index.html`, assets and other static files. To build on your laptop and deploy to the server, upload only `frontend/`:

```bash
rsync -az frontend/ user@server:/opt/tips/frontend/
```

Replace `user@server` and `/opt/tips` with your server and checkout path. Do not upload `frontend-source/node_modules/`. The output is static and works on Linux regardless of the operating system or CPU architecture of the build machine.

To build on the server instead, install Node.js 22.12+ and npm there and run the same command in the checkout; the built files appear in `frontend/`. `frontend/` is generated and is not tracked by Git, so a fresh clone needs a build. Point the Nginx `root` at `frontend/` as described below.

## Gunicorn

```bash
python -m gunicorn -c config/gunicorn.conf.py core.wsgi:application
```

Keep this process running while checking the site. In another terminal try `curl -fsS http://127.0.0.1:8000/tips_api/get_server_load/`. Set `API_PORT` and `GUNICORN_WORKERS` as needed. Keep the API on loopback. Trust proxy headers only when Nginx controls incoming requests.

## Host Nginx

Adapt [the server block](../config/nginx.conf.example) and include it once in the host Nginx `http` context. On Ubuntu, a common location is `/etc/nginx/conf.d/tips.conf`. Check for existing sites and port conflicts first. Nginx does not read `.env`.

1. Set `root` to the absolute path of `frontend/`. Set the two aliases to the public directories under `TIPS_DATA_DIR`, keeping trailing slashes.
2. Grant the Nginx worker traversal of parent directories and read access to public files. The setup helper creates private directories. Grant narrowly scoped access or publish public files in a separate web root. Keep `.env`, SQLite and reference files private.
3. Match `proxy_pass` to `API_PORT`. The example listens on `127.0.0.1:8080`. For public access configure your domain, TLS and `DJANGO_ALLOWED_HOSTS` and leave `DJANGO_DEBUG=0`.
4. Review the site configuration before reloading your host service.

```bash
sudo nginx -t && sudo systemctl reload nginx
bash scripts/check.sh http://127.0.0.1:8080
```

Expect a homepage response of 200 and `count_all` of zero for an empty catalog. Download links require the corresponding public files.

## Optional systemd startup

Adapt [the service example](../config/tips.service.example). Set `User`, `WorkingDirectory` and the absolute Python executable printed above. Set `PATH` to include any external software directories. The service reads the same `.env` through the application. Stop your foreground Gunicorn process before starting the service.

Install your reviewed unit as `/etc/systemd/system/tips.service` after checking for an existing service of that name. Then run

```bash
sudo systemd-analyze verify /etc/systemd/system/tips.service
sudo systemctl daemon-reload
sudo systemctl enable --now tips.service
sudo systemctl status tips.service
```
