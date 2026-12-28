import os
from pathlib import Path

from dotenv import load_dotenv

root = Path(__file__).resolve().parents[1]
load_dotenv(root / '.env', interpolate=False)
chdir = str(root / 'backend')
bind = f"127.0.0.1:{int(os.getenv('API_PORT', '8000'))}"
workers = int(os.getenv('GUNICORN_WORKERS', '4'))
threads = 2
timeout = 330
control_socket_disable = True
accesslog = '-'
errorlog = '-'
