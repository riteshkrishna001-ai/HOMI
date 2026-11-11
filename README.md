# Homi · Peer Help for MCE Hassan

Homi is a full-stack Django 5 peer-help platform for engineering students at Malnad College of Engineering (MCE), Hassan. It preserves the complete editorial landing page, mobile-first bento hub, Leaflet campus map, and accessible interface while replacing all `localStorage` preview state and sample arrays with real authentication, PostgreSQL/SQLite persistence, CSRF protection, rate limiting, and an offline-capable emergency service worker.

## Project Location

To keep the existing prototype files and academic documents in `Lobby/` intact, the full-stack Django application lives cleanly inside `homi-website/`.

## Features Implemented

- **Public pages**: Landing page (`/`) with interactive Leaflet map, filter chips, helpful preview, and USN join handoff; Login / Sign up page (`/login/`) with USN + password authentication.
- **USN Authentication (`^4MC\d{2}[A-Z]{2}\d{3}$`)**:
  - Students sign up and log in with their MCE USN and a password hashed via Django's default PBKDF2 hasher.
  - Department name and current year of study (1–4, advancing each July) are derived from the USN automatically.
  - Protected pages redirect unauthenticated users to `/login/?next=...` with open-redirect validation; logout uses a CSRF-protected `POST`.
- **Places & Interactive Map (`/places/`)**:
  - 14 senior-verified Hassan places seeded via management command across Hostels & PGs, Food & messes, Restorative spaces, Transit, and 24/7 medical.
  - Leaflet + OpenStreetMap markers, live search, category chips, `?c=` and `?q=` URL state, saved-places filter (`?c=saved`), and server-persisted place saving.
- **Community Q&A (`/community/`)**:
  - Seeded with the two starter questions and answers.
  - Freshers (and students checking "Post anonymously") hide their identity (`Anonymous fresher` / `Anonymous student`), and USNs are **never** exposed to other users anywhere in HTML or JSON.
  - Answers from students in **year 2 and above** automatically carry the `★ Senior guide` badge.
  - Helpful votes enforce one vote per user per answer at both the view and database constraint level.
- **Friend Matching (`/friends/`)**:
  - Server-side compatibility scoring against real registered users: base 50, +15 same department, +10 within 1 year, +15 same hometown, +10 per shared goal, capped at 100.
- **Study Hub (`/study/`)**:
  - Join/leave study groups and create new groups persisted in the database.
- **Campus Events (`/events/`)**:
  - View campus events and toggle RSVPs persisted in the database.
- **Direct Messages (`/messages/`)**:
  - One-to-one threads between real registered users ordered newest last, with automatic 3-second polling when the tab is visible.
- **Emergency & Offline Service Worker (`/emergency/`, `/sw.js`)**:
  - Tap-to-call numbers (`+91 8172 268200`, `+91 80 6818 8100`, `108`) and 24/7 medical places.
  - Root-scoped Service Worker (`/sw.js`) caches the app shell, emergency JSON API, and offline emergency shell so `/emergency/` remains usable without connectivity.
- **Profile (`/profile/`)**:
  - Update full name, hometown, and matching goals; clear personal saved places, study group memberships, and event RSVPs; log out.

## Design & Behavioral Choices Made

1. **Login & Sign up tabs on `/login/`**: Added a compact `Log in` / `Create account` toggle using the existing `.chip` styles so students can both register a USN with a password and sign back in without redesigning the card. Entering a USN on the landing page pre-fills the `Create account` tab.
2. **Preserved seeded baseline counts**: Seeded Q&A answers (`18` and `9` helpful), study groups (`8`, `11`, `6`, `9` members), and events (`42`, `27`, `19`, `33` going) keep their initial baseline counters while tracking every real user vote, membership, and RSVP in relational tables (`HelpfulVote`, `StudyGroup.members`, `Event.attendees`). Newly created items start from `0`.
3. **Demo student accounts in `seed_homi`**: Because Friend Matching and Direct Messages work against real registered `User` rows rather than hardcoded JS arrays, `manage.py seed_homi` also creates 8 real student `User` + `Profile` accounts (including Prachi Sharma for the seeded answer) with a hashed password (`HomiMce2026!` by default, override via `HOMI_SEED_PASSWORD` or `--password`).
4. **Clear saved activity on `/profile/`**: Clears the current user's personal `SavedPlace`, `StudyGroup` memberships, and `Event` RSVPs without deleting shared community questions or messages belonging to other students.
5. **Privacy**: No user's USN is ever rendered to other users anywhere in HTML templates or JSON responses (the landing page preview shows `Anonymous freshman` without a USN).
6. **Legacy `.html` URLs**: Requests to `/login.html`, `/explore.html`, etc. redirect cleanly to the corresponding Django routes while preserving query parameters.

## Local Setup

```bash
cd homi-website
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py seed_homi
python manage.py collectstatic --noinput
python manage.py runserver
```

Visit `http://127.0.0.1:8000/`.

To sign in quickly using a seeded account:
- **Fresher (1st year CS)**: USN `4MC26CS014` / password `HomiMce2026!`
- **Senior guide (4th year CS)**: USN `4MC23CS042` / password `HomiMce2026!`

Or click **Create account** on `/login/` to register any valid MCE USN (`^4MC\d{2}[A-Z]{2}\d{3}$`).

## Environment Variables

See `.env.example`:

| Variable | Description | Default / Example |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | Django cryptographic signing key (required when `DJANGO_DEBUG=False`) | Random long string |
| `DJANGO_DEBUG` | Enable debug mode (`True` / `False`) | `False` |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated hostnames | `127.0.0.1,localhost` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Comma-separated trusted origins | `http://127.0.0.1:8000,http://localhost:8000` |
| `DATABASE_URL` | PostgreSQL connection URL (leave empty to use local SQLite) | `postgresql://...` |
| `DJANGO_SECURE_SSL_REDIRECT` | Redirect HTTP to HTTPS & enable HSTS (`True` in production) | `False` |
| `DJANGO_SECURE_COOKIES` | Set `SESSION_COOKIE_SECURE` & `CSRF_COOKIE_SECURE` (`True` in production) | `False` |
| `HOMI_SEED_PASSWORD` | Optional password used when seeding demo student accounts | `HomiMce2026!` |

## Seeding Data

```bash
python manage.py seed_homi
```

The command is idempotent and can be run repeatedly without duplicating places, questions, groups, events, or users.

## Running Automated Tests

Run tests from inside `homi-website/`:

```bash
python manage.py test -v 2
```

## Deploying to Render

This repository includes `Procfile`, `render.yaml`, `gunicorn`, `whitenoise`, and `dj-database-url` with PostgreSQL support.

### Option A: One-click Blueprint (`render.yaml`)

1. Push the `homi-website/` folder to a GitHub repository.
2. In the Render Dashboard, choose **New + -> Blueprint** and select your repository.
3. Render reads `render.yaml`, provisions the `homi-db` PostgreSQL database and `homi-mce` web service, generates `DJANGO_SECRET_KEY`, runs migrations, seeds data, runs `collectstatic`, and starts `gunicorn config.wsgi:application`.

### Option B: Manual Render Web Service

1. Create a PostgreSQL instance on Render and copy its **Internal Database URL**.
2. Create a Python **Web Service** pointing to your repository:
   - **Build Command**: `pip install -r requirements.txt && python manage.py migrate --noinput && python manage.py seed_homi && python manage.py collectstatic --noinput`
   - **Start Command**: `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT`
3. Set environment variables:
   - `DJANGO_SECRET_KEY`: generate a secure random value
   - `DJANGO_DEBUG`: `False`
   - `DJANGO_ALLOWED_HOSTS`: `<your-service>.onrender.com`
   - `DJANGO_CSRF_TRUSTED_ORIGINS`: `https://<your-service>.onrender.com`
   - `DJANGO_SECURE_SSL_REDIRECT`: `True`
   - `DJANGO_SECURE_COOKIES`: `True`
   - `DATABASE_URL`: your Render PostgreSQL URL
