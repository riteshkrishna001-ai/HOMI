from datetime import date
import re

from django.core.cache import cache
from django.utils import timezone

USN_RE = re.compile(r'^4MC(\d{2})([A-Z]{2})(\d{3})$')

BRANCHES = {
    'CS': 'Computer Science',
    'CB': 'CS & Business Systems',
    'IS': 'Information Science',
    'EC': 'Electronics & Communication',
    'EE': 'Electrical',
    'ME': 'Mechanical',
    'CV': 'Civil',
    'AI': 'AI & Machine Learning',
    'AD': 'AI & Data Science',
}

ORDINALS = ['1st', '2nd', '3rd', '4th']

GOALS = ['Placements', 'Higher studies', 'Startups', 'Research', 'Sports']

PLACE_CATEGORY_META = {
    'pg': ('H', 'Hostels & PGs'),
    'food': ('M', 'Food & messes'),
    'places': ('G', 'Restorative spaces'),
    'transit': ('T', 'Transit'),
    'medical': ('+', '24/7 medical'),
}

QUESTION_CATEGORIES = {
    'pg': 'Hostels & PGs',
    'food': 'Food & messes',
    'places': 'Restorative spaces',
    'transit': 'Transit',
    'medical': '24/7 medical',
    'general': 'Something else',
}

EMERGENCY_NUMBERS = [
    {
        'label': 'Sanjeevini Casualty, 24/7',
        'display': '+91 8172 268200',
        'href': 'tel:+918172268200',
    },
    {
        'label': 'Campus security',
        'display': '+91 80 6818 8100',
        'href': 'tel:+918068188100',
    },
    {
        'label': 'Ambulance (toll-free)',
        'display': '108',
        'href': 'tel:108',
    },
]


def derive_usn_info(usn: str, reference_date: date | None = None) -> dict | None:
    """Validate an MCE USN and derive department and year of study."""
    normalized = (usn or '').strip().upper()
    match = USN_RE.match(normalized)
    if not match:
        return None
    admission_year = 2000 + int(match.group(1))
    code = match.group(2)
    today = reference_date or timezone.localdate()
    # Academic year advances in July (month >= 7, matching JS getMonth() >= 6)
    year = today.year - admission_year + (1 if today.month >= 7 else 0)
    year = max(1, min(4, year))
    return {
        'usn': normalized,
        'code': code,
        'dept': BRANCHES.get(code, code),
        'year': year,
        'ordinal': ORDINALS[year - 1],
    }


def compute_match_score(me_profile, other_profile, reference_date: date | None = None) -> dict:
    """Compute peer compatibility score (50 base, capped at 100) and reasons."""
    reasons = []
    score = 50

    if me_profile.department_code == other_profile.department_code:
        score += 15
        reasons.append('Same department')

    me_year = me_profile.get_year(reference_date)
    other_year = other_profile.get_year(reference_date)
    if abs(me_year - other_year) <= 1:
        score += 10
        reasons.append('Close in year')

    me_town = (me_profile.hometown or '').strip().lower()
    other_town = (other_profile.hometown or '').strip().lower()
    if me_town and other_town and me_town == other_town:
        score += 15
        reasons.append('Same hometown')

    me_goals = [g for g in (me_profile.goals or []) if g in GOALS]
    other_goals = set(other_profile.goals or [])
    shared = [g for g in me_goals if g in other_goals]
    score += 10 * len(shared)
    reasons.extend(shared)

    return {'score': min(100, score), 'reasons': reasons}


def get_client_ip(request) -> str:
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR', '')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', 'unknown')


def is_rate_limited(scope: str, identifier: str, limit: int, window_seconds: int) -> bool:
    """Simple cache-backed fixed-window rate limiter."""
    key = f'rl:{scope}:{identifier}'
    count = cache.get(key)
    if count is None:
        cache.set(key, 1, timeout=window_seconds)
        return False
    if int(count) >= limit:
        return True
    try:
        cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=window_seconds)
    return False
