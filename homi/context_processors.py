import hashlib
from pathlib import Path

from django.conf import settings


def _compute_asset_version() -> str:
    hasher = hashlib.sha256()
    static_dir = Path(settings.BASE_DIR) / 'static'
    for rel in ('app.css', 'landing.css', 'js/common.js'):
        p = static_dir / rel
        if p.exists():
            hasher.update(p.read_bytes())
    return hasher.hexdigest()[:10]


def asset_version(request):
    return {'asset_version': _compute_asset_version()}
