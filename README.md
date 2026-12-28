# TIPS

TIPS serves a Vue website and a Django API. Choose one deployment per data directory. Both use the same source tree, Nginx, Gunicorn and two SQLite files. A first launch creates an empty catalog for checking the installation. The research datasets are distributed separately.

## Quick start with Docker

Use an x86-64 Linux host with AVX2, Docker Engine, Compose v2, Bash and OpenSSL. From a fresh source checkout, run

```bash
bash scripts/configure.sh
docker compose up -d --build --wait
curl -fsS -X POST http://127.0.0.1:8080/tips_api/get_orders/
```

Open [the local website](http://127.0.0.1:8080/). Expect an empty orders list before installing data. The build downloads dependencies and compiles the frontend locally. Only the `app` container runs. No project image download or separate database server is required.

## Native Linux

With Python 3.12, Node 22.12+, npm and Nginx installed, run `bash deploy/native/install.sh` from a dedicated checkout. Follow the [systemd instructions](docs/installation.md#native-linux) to start both processes as your user.

## Guides

- [Installation and configuration](docs/installation.md) covers host requirements, data paths and development.
- [Maintenance](docs/maintenance.md) covers logs, backups, upgrades, migration and tests.

Keep the generated `.env` private. Store SQLite on a local filesystem. The historical MySQL release instructions and SQL schema apply only to archived releases.
