import hashlib
from pathlib import Path

from django.conf import settings


def _compute_asset_version() -> str:
    hasher = hashlib.sha256()
    static_dir = Path(settings.BASE_DIR) / 'static'
    candidates = [static_dir / 'app.css', static_dir / 'landing.css']
    js_dir = static_dir / 'js'
    if js_dir.exists():
        candidates.extend(sorted(js_dir.glob('*.js')))
    for p in candidates:
        if p.exists():
            hasher.update(p.read_bytes())
    return hasher.hexdigest()[:10]


def asset_version(request):
    return {'asset_version': _compute_asset_version()}
