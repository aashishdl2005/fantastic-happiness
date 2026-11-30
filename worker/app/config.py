import os
from pathlib import Path

DATA_DIR = Path(os.getenv('CLIPFORGE_DATA_DIR', '/data')).resolve()
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / 'clipforge.sqlite3'
REDIS_URL = os.getenv('REDIS_URL', 'redis://redis:6379/0')
API_SECRET = os.getenv('CLIP_WORKER_SECRET', '')
MAX_VIDEO_SECONDS = int(os.getenv('MAX_VIDEO_SECONDS', '7200'))
JOB_TIMEOUT_SECONDS = int(os.getenv('JOB_TIMEOUT_SECONDS', '21600'))
AUTOCLIP_HOME = Path(os.getenv('AUTOCLIP_HOME', str(DATA_DIR / 'autoclip-home'))).resolve()
AUTOCLIP_HOME.mkdir(parents=True, exist_ok=True)
R2_ENDPOINT_URL = os.getenv('R2_ENDPOINT_URL', '')
R2_ACCESS_KEY_ID = os.getenv('R2_ACCESS_KEY_ID', '')
R2_SECRET_ACCESS_KEY = os.getenv('R2_SECRET_ACCESS_KEY', '')
R2_BUCKET = os.getenv('R2_BUCKET', '')
R2_PUBLIC_BASE_URL = os.getenv('R2_PUBLIC_BASE_URL', '').rstrip('/')
R2_PRESIGN_SECONDS = int(os.getenv('R2_PRESIGN_SECONDS', '86400'))
