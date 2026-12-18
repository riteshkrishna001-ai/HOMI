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

## Seeding Data & Admin Access

```bash
python manage.py seed_homi
```

The command is idempotent and can be run repeatedly without duplicating places, questions, groups, events, or users (existing student profile edits are preserved).

To create or promote a staff administrator (granting access to `/control/` and `/admin/`):

```bash
python manage.py create_homi_admin --usn 4MC23CS042 --password "ChooseAStrongPassword!" --name "Campus Admin"
```

Or in production (e.g. Render), set optional `HOMI_ADMIN_USN` and `HOMI_ADMIN_PASSWORD` environment variables before `seed_homi` runs. Staff controls appear automatically on `/profile/` for staff accounts (`is_staff=True`) and return `403` for non-staff students.

## Running Automated Tests

Run tests from inside `homi-website/`:

```bash
python manage.py test -v 2
```

## Publishing / Deploying to Production

This repository includes `render.yaml`, `Procfile`, `Dockerfile`, `gunicorn`, `whitenoise`, `dj-database-url` (PostgreSQL), `/healthz/`, `/robots.txt`, `/manifest.webmanifest`, `/favicon.ico`, and custom `404`/`500` templates.

### Option A: One-Click Blueprint on Render (Recommended)

1. Initialize a GitHub (or GitLab) repository and push the `homi-website/` directory as the repository root:
   ```bash
   cd homi-website
   git remote add origin https://github.com/<your-username>/<your-repo>.git
   git push -u origin master
   ```
2. In the [Render Dashboard](https://dashboard.render.com/), choose **New + -> Blueprint** and select your repository.
3. Render automatically reads `render.yaml`:
   - Provisions the `homi-db` PostgreSQL database.
   - Builds dependencies and runs `collectstatic --noinput`.
   - Generates a secure `DJANGO_SECRET_KEY`, applies `migrate --noinput` + `seed_homi`, health-checks `/healthz/`, and launches `gunicorn config.wsgi:application`.

### Option B: Manual Render Web Service or Any PaaS (Railway / Koyeb / Fly.io)

1. Provision a PostgreSQL database and copy its connection string (`DATABASE_URL`).
2. Deploy via `Procfile`, `Dockerfile`, or Python Web Service:
   - **Build Command**: `pip install -r requirements.txt && python manage.py collectstatic --noinput`
   - **Start Command**: `python manage.py migrate --noinput && python manage.py seed_homi && gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 60`
   - **Health Check Path**: `/healthz/`
3. Set environment variables:
   - `DJANGO_SECRET_KEY`: generate a secure random value (50+ characters)
   - `DJANGO_DEBUG`: `False`
   - `DJANGO_ALLOWED_HOSTS`: `<your-domain>` (Render, Railway, Koyeb, and Fly hostnames are also auto-detected from platform env vars)
   - `DJANGO_CSRF_TRUSTED_ORIGINS`: `https://<your-domain>`
   - `DJANGO_SECURE_SSL_REDIRECT`: `True`
   - `DJANGO_SECURE_COOKIES`: `True`
   - `DATABASE_URL`: your PostgreSQL URL
   - `HOMI_SEED_PASSWORD`: *(optional)* custom password for demo student accounts on first boot

### Option C: 100% Free Forever (No Credit Card) on Vercel + Neon PostgreSQL

1. Create a free PostgreSQL database on **[Neon](https://neon.tech/)** (via GitHub sign-in) and copy its `DATABASE_URL` (`postgresql://...?sslmode=require`).
2. Sign in to **[Vercel](https://vercel.com/)** with **GitHub** (Hobby plan is free forever, no credit card required) and import `riteshkrishna001-ai/HOMI`.
3. Add these **Environment Variables** in Vercel Project Settings:
   - `DJANGO_SECRET_KEY`: a long random secret (50+ characters)
   - `DJANGO_DEBUG`: `False`
   - `DJANGO_SECURE_SSL_REDIRECT`: `False` *(Vercel handles HTTPS redirect at the edge)*
   - `DJANGO_SECURE_COOKIES`: `True`
   - `DATABASE_URL`: your Neon PostgreSQL connection string
   - `HOMI_ADMIN_USN` & `HOMI_ADMIN_PASSWORD`: *(optional)* auto-promotes your admin USN during deploy
4. Click **Deploy** — [vercel.json](vercel.json) runs `collectstatic`, migrates Neon, seeds data, and deploys Django natively to `https://<project>.vercel.app`.

### Option D: Run with Docker

```bash
docker build -t homi-mce .
docker run -p 8000:8000 \
  -e DJANGO_SECRET_KEY="replace-with-random-secret" \
  -e DJANGO_DEBUG=False \
  -e DJANGO_ALLOWED_HOSTS="localhost,127.0.0.1" \
  -e DJANGO_CSRF_TRUSTED_ORIGINS="http://localhost:8000" \
  homi-mce
```
