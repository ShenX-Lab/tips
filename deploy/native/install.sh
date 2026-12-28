#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
export PATH="$PATH:/usr/sbin"
[[ $(uname -s) == Linux ]] || { echo 'Linux is required.' >&2; exit 1; }
[[ $PWD =~ ^/[a-zA-Z0-9_./-]+$ ]] || { echo 'Use a simple path without spaces for systemd.' >&2; exit 1; }
python_bin=${PYTHON_BIN:-python3.12}
for tool in "$python_bin" node npm nginx; do command -v "$tool"; done
"$python_bin" -c 'import sys, sqlite3; assert sys.version_info[:2] == (3, 12), "Use Python 3.12"'
node -e 'const [major,minor]=process.versions.node.split(".").map(Number); if(major<22 || (major===22 && minor<12)) throw Error("Use Node 22.12+")'
if [[ ! -f .env ]]; then bash scripts/configure.sh; fi
if [[ ! -e .venv ]]; then "$python_bin" -m venv .venv; fi
.venv/bin/python -c 'import sys; assert sys.version_info[:2] == (3, 12)'
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
(
    cd frontend
    npm ci --no-audit --no-fund
    npm run build-only
)
.venv/bin/python mysite/manage.py check
.venv/bin/python deploy/nginx.py --check
.venv/bin/python mysite/manage.py init_sqlite
.venv/bin/python mysite/manage.py migrate --noinput
mkdir -p .run
for unit in tips tips-web; do
    sed "s|@ROOT@|$PWD|g" "deploy/native/$unit.service.in" > ".run/$unit.service"
done
for tool in mmseqs foldseek blastdbcmd; do
    command -v "$tool" || echo "Optional executable missing: $tool" >&2
done
echo 'Units are ready in .run/. See docs/installation.md to enable them.'
