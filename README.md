# TIPS

TIPS is a Vue website and Django API for browsing and downloading insect protein data. The API reads a SQLite catalog and stores visits and sessions in a separate SQLite database. Research datasets are distributed separately. A fresh installation starts with an empty catalog.

## Run on Linux

Choose your own Python 3.15.3 environment and install the packages there. Nginx serves the compiled website and proxies API requests to Gunicorn. Only Nginx and Gunicorn need to keep running. Node.js is needed only to build the frontend, not to serve it.

On the server, from the checkout root:

```bash
git clone https://github.com/ShenX-Lab/tips.git
cd tips
python -m pip install -r requirements.txt
bash scripts/configure.sh
# Review .env before initializing the databases.
python backend/manage.py init_sqlite
python backend/manage.py migrate --noinput
python -m gunicorn -c config/gunicorn.conf.py core.wsgi:application
```

Build the Vue frontend from `frontend-source/` with Node.js 22.12+ and npm. The build writes the deployable site to `frontend/`:

```bash
(cd frontend-source && npm ci && npm run build)
# The default base path is /tips/. Set VITE_BASE=/ to serve at the site root.
```

Upload only the compiled `frontend/` directory to the server, or run the same build command on the server if Node.js is installed there:

```bash
rsync -az frontend/ user@server:/opt/tips/frontend/
```

Replace `user@server` and `/opt/tips` with your server and checkout path. Do not upload `frontend-source/node_modules/`. The server does not need Node.js at runtime. `frontend/` is generated and is not tracked by Git.

Gunicorn serves the API on `127.0.0.1:8000`. Follow the [host Nginx instructions](docs/installation.md#host-nginx) to serve the website at [localhost:8080](http://127.0.0.1:8080/). The sample paths assume `/opt/tips`. Adjust them to your installation.

- [Installation and configuration](docs/installation.md) covers dependencies, data directories, frontend deployment and optional systemd startup.
- [Maintenance](docs/maintenance.md) covers upgrades, backups, recovery and checks. Existing installations should read it before updating.
- [License](LICENSE)
