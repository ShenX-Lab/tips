# TIPS

TIPS is a Vue website and Django API for browsing and downloading insect protein data. The API reads a SQLite catalog and stores visits and sessions in a separate SQLite database. Research datasets are distributed separately. A fresh installation starts with an empty catalog.

## Run on Linux

Choose your own Python 3.12 environment and install the packages there. Use Node.js 22.12+ and npm to build the frontend. Nginx serves the compiled website and proxies API requests to Gunicorn. Only Nginx and Gunicorn need to keep running.

```bash
git clone https://github.com/ShenX-Lab/tips.git
cd tips
python -m pip install -r requirements.txt
bash scripts/configure.sh
# Review .env before initializing the databases.
python backend/manage.py init_sqlite
python backend/manage.py migrate --noinput
(cd frontend && npm ci && npm run build-only)
python -m gunicorn -c config/gunicorn.conf.py core.wsgi:application
```

Gunicorn serves the API on `127.0.0.1:8000`. Follow the [host Nginx instructions](docs/installation.md#host-nginx) to serve the website at [localhost:8080](http://127.0.0.1:8080/). The sample paths assume `/opt/tips`. Adjust them to your installation.

- [Installation and configuration](docs/installation.md) covers dependencies, data directories and optional systemd startup.
- [Maintenance](docs/maintenance.md) covers upgrades, backups, recovery and checks. Existing installations should read it before updating.
- [License](LICENSE)
