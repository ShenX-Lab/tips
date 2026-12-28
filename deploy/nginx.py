"""Run an independent, unprivileged Nginx instance or check its configuration."""
import os
import sys
from ipaddress import IPv4Address
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'mysite'))
from mysite.settings import DATA_DIR


def port(key, default):
    value = int(os.getenv(key, default))
    if not 1 <= value <= 65535:
        raise ValueError(key)
    return str(value)


def safe(path):
    if any(c in str(path) for c in '$"\\\r\n'):
        raise ValueError(f'Unsupported Nginx path: {path}')
    return str(path)


run = Path(os.getenv('TIPS_RUN_DIR', root / '.run')).resolve()
run.mkdir(mode=0o700, parents=True, exist_ok=True)
safe(run)
server = (root / 'docker/nginx.conf').read_text()
for key, value in {
    'BIND': str(IPv4Address(os.getenv('WEB_BIND', '127.0.0.1'))),
    'PORT': port('WEB_PORT', 8080), 'API_PORT': port('API_PORT', 8000),
    'FRONTEND': safe(root / 'frontend/dist'), 'DATA': safe(DATA_DIR),
    'ACCESS_LOG': 'off',
}.items():
    server = server.replace(f'@{key}@', value)

config = run / 'nginx.conf'
paths = ''.join(f'{name}_temp_path "{run}/{name}";\n' for name in
                ('client_body', 'proxy', 'fastcgi', 'uwsgi', 'scgi'))
config.write_text(f'''pid "{run}/nginx.pid";
error_log stderr warn;
events {{ worker_connections 1024; }}
http {{
    access_log off;
    include /etc/nginx/mime.types;
    default_type application/octet-stream;
    {paths}
    {server}
}}
''')
args = ['nginx', '-e', 'stderr', '-c', str(config), '-g', 'daemon off;']
if sys.argv[1:] == ['--check']:
    args.append('-t')
os.execvp('nginx', args)
