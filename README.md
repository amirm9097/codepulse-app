# CODEPULSE

CODEPULSE is a competitive-programming progress workspace. Track problems, contests, goals, and spaced reviews. Read real analytics from your own records. Use it in English or Persian.

The repository has two apps:

- `backend/` — Django REST API with PostgreSQL, JWT auth, and eight domain apps.
- `frontend/` — Next.js App Router UI with a complete dark/light theme and English/Persian RTL support.

No Docker is used. All commands below run on native Windows 11.

## Features

| Area | What works |
| --- | --- |
| Dashboard | Solved count from the Codeforces profile, current and max rating, streak, solved-by-rating distribution, 365-day heatmap, rating chart, topic mastery, recent activity, upcoming contests, active goals, recommendations, and today's plan |
| Today's plan | Four daily items from due reviews, weak topics, and a target rating taken from an active rating goal. The list is stable for one day, and a problem can be marked solved from the plan |
| Friends | Private groups with an invite code, and a leaderboard for solved count, streak, weekly solves, and rating |
| Problem explorer | Search, filter by platform/status/difficulty/official rating, sorting, pagination, add/edit/delete, notes, attempt history, bulk actions, bookmarks |
| Contests | Add/edit upcoming and past contests, rank and rating changes, per-contest problem breakdown, live Codeforces discovery, countdown, and a calendar file (.ics) download |
| Analytics | Acceptance rate, attempt totals, average and median solving time, difficulty distribution, topic performance, rating progression, weekly and monthly charts, data-driven insights |
| Goals | Practice, rating, topic, contest, review, and general goals. Deadlines, progress logs, completion and archive states. A goal can follow the Codeforces solved total, so its progress updates on every sync |
| Reviews | SM-2 spaced repetition, due queue, focus mode with four ratings, interval/ease/repetition tracking, 30-day retention |
| Integrations | Codeforces handle connection with real API sync that runs on every page load. Manual JSON import for CodeChef, AtCoder, LeetCode, and Quera. Sync history and errors |
| Settings | Profile and avatar, display preferences, notification switches, privacy, a public progress page with a private link, password change, JSON export, account deletion |
| Accounts | Email login, registration, JWT refresh, logout with token blacklist, password reset by email |
| Interface | Command palette, notification center, toasts, responsive layout, dark/light themes, full English/Persian localization with localized dates and numbers |

All figures come from stored records. Sample data exists only when you run the optional seed command, and that command refuses accounts with a live platform connection.

## Stack

- Frontend: Next.js 16, React 19, TypeScript, Tailwind CSS 4, Recharts, Lucide, Vitest, Testing Library
- Backend: Python 3.12+, Django 5.2, Django REST Framework, SimpleJWT, drf-spectacular, django-filter
- Database: PostgreSQL 16+
- Fonts: Inter (Latin) and Vazirmatn (Persian), bundled with Fontsource

## Requirements

- Python 3.12 or newer
- Node.js 20.9 or newer
- PostgreSQL 16 or newer, running as a Windows service
- Git Bash or PowerShell

## Backend setup (PowerShell)

```powershell
cd backend
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend\.env`:

- Set a unique `DJANGO_SECRET_KEY` of at least 50 characters. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(64))"`.
- Set `POSTGRES_PASSWORD` to your local PostgreSQL password.
- Keep `DJANGO_DEBUG=True` for local use.

Create the database. Use pgAdmin, or run `createdb` if PostgreSQL `bin` is on `PATH`:

```powershell
createdb -U postgres codepulse
```

Then apply migrations and start the API:

```powershell
python manage.py migrate
python manage.py check
python manage.py createsuperuser
python manage.py runserver
```

API base: `http://127.0.0.1:8000/api/`
Swagger UI: `http://127.0.0.1:8000/api/docs/`
OpenAPI schema: `http://127.0.0.1:8000/api/schema/`

### Demo data (optional)

To explore the app with realistic records:

```powershell
python manage.py seed_demo
```

This creates `demo@codepulse.local` with password `DemoPass12345!` and clearly labeled sample records. It never runs automatically. It refuses to add sample records to an account that has a live platform connection, so sample data cannot pollute a real Codeforces account. Skip this command when you want live data only.

The demo account is visible on the login screen. Remove it before any public deployment.

## Frontend setup (second PowerShell window)

```powershell
cd frontend
Copy-Item .env.example .env.local
npm install
npm run dev
```

Open `http://localhost:3000`.

`NEXT_PUBLIC_API_URL` must point at the API base, for example `http://127.0.0.1:8000/api`.

## Environment variables

### Backend (`backend/.env`)

| Variable | Purpose |
| --- | --- |
| `DJANGO_SECRET_KEY` | Signing key. Required. Refuses to start with a short or placeholder key when `DEBUG=False` |
| `DJANGO_DEBUG` | `True` for local development |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated hosts |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT` | Database connection |
| `POSTGRES_CONN_MAX_AGE` | Persistent connection seconds |
| `CORS_ALLOWED_ORIGINS` | Exact allowed frontend origins |
| `CORS_ALLOWED_ORIGIN_REGEXES` | Extra origin patterns. In debug, any localhost port is allowed by default |
| `CSRF_TRUSTED_ORIGINS` | Trusted origins for unsafe requests |
| `DJANGO_TIME_ZONE` | Server time zone, default `UTC` |
| `FRONTEND_URL` | Base URL used in password reset links |
| `DJANGO_EMAIL_BACKEND` | Console backend by default. Set SMTP values for real email |
| `DJANGO_EMAIL_HOST`, `DJANGO_EMAIL_PORT`, `DJANGO_EMAIL_USER`, `DJANGO_EMAIL_PASSWORD`, `DJANGO_EMAIL_USE_TLS`, `DJANGO_DEFAULT_FROM_EMAIL` | SMTP delivery |
| `EMAIL_CONSOLE_BACKEND` behaviour | With the console backend, reset emails print in the runserver terminal |

### Frontend (`frontend/.env.local`)

| Variable | Purpose |
| --- | --- |
| `NEXT_PUBLIC_API_URL` | Base URL of the REST API, including `/api` |

## Password reset locally

1. Open `/forgot-password` and submit a registered email.
2. Read the reset link in the backend terminal.
3. Open the link and set a new password.

The API always returns the same message, so it does not reveal whether an account exists.

## Platform integrations

| Platform | Method | Notes |
| --- | --- | --- |
| Codeforces | Automatic sync with the official public API | Imports every solved problem, official rating and tags, first-solve time, rated contests, contest problem breakdown, and rating history. Submissions are paginated, deduplicated by contest/problem index, and enriched from the official problemset catalog. The all-time solved total from the Codeforces profile is stored separately, because the public API can omit submissions. Cached and rate-limited |
| CodeChef | Manual JSON import | No supported public API. The handle is stored for reference only |
| AtCoder | Manual JSON import | No official public API |
| LeetCode | Manual JSON import | GraphQL is not a supported public API for this use |
| Quera | Manual JSON import | No public API |

Import format:

```json
[
  {
    "external_id": "123",
    "title": "Problem name",
    "url": "https://example.com/problem/123",
    "difficulty": "medium",
    "topics": ["dynamic programming", "graphs"],
    "solved_at": "2026-01-15T10:00:00Z"
  }
]
```

The importer skips duplicates by platform and external ID, reports created and updated counts, and never invents missing fields. The UI labels each platform as automatic or manual.

## Main API routes

| Route | Purpose |
| --- | --- |
| `POST /api/auth/register/` | Create account |
| `POST /api/token/` | Obtain access and refresh token |
| `POST /api/token/refresh/` | Refresh access token |
| `POST /api/auth/logout/` | Blacklist refresh token |
| `GET/PATCH /api/auth/profile/` | Read or update profile and preferences |
| `POST /api/auth/avatar/` | Upload avatar |
| `POST /api/auth/change-password/` | Change password |
| `POST /api/auth/password-reset/` | Request reset email |
| `POST /api/auth/password-reset/confirm/` | Set new password |
| `GET /api/auth/export/` | Download all user data as JSON |
| `DELETE /api/auth/account/` | Delete account with password confirmation |
| `GET /api/overview/` | Dashboard aggregate |
| `GET /api/analytics/` | Analytics aggregate |
| `GET /api/search/?q=` | Global search |
| `/api/problems/` | Problem CRUD, filters, search, ordering |
| `POST /api/problems/bulk/` | Bulk status, bookmark, or delete |
| `/api/problems/{id}/attempts/` | Attempt list and create |
| `POST /api/problems/{id}/review/` | Schedule a problem for review |
| `/api/contests/` | Contest CRUD |
| `GET /api/contests/{id}/problems/` | Per-contest problem breakdown |
| `GET /api/contests/rating_history/` | Rating series for contests |
| `/api/rating-history/` | Full rating history resource |
| `GET /api/contests/discover/` | Live Codeforces contests |
| `/api/goals/` | Goal CRUD |
| `POST /api/goals/{id}/progress/` | Log progress |
| `/api/reviews/` | Review queue |
| `POST /api/reviews/{id}/complete/` | Submit rating: `again`, `hard`, `good`, `easy` |
| `GET /api/reviews/stats/` | Queue and retention statistics |
| `GET /api/integrations/` | Platform catalog and accounts |
| `GET /api/plan/` | Today's practice plan |
| `POST /api/groups/`, `GET /api/groups/{id}/leaderboard/` | Private groups and their leaderboard |
| `GET /api/public/profile/{token}/` | Public read-only progress page |
| `GET /api/contests/calendar/` | Contests as an .ics calendar file |
| `POST /api/integrations/auto-sync/` | Sync connected platforms on every app load, reload, or F5 |
| `POST /api/integrations/sync/` | Sync one Codeforces account now |
| `POST /api/integrations/import/` | Manual JSON import |
| `GET /api/integrations/{id}/records/` | Sync history for one platform account |
| `/api/notifications/` | Notification list and read state |
| `GET /api/health/` | Health check |

Every data route requires a bearer access token. Queries are scoped to the authenticated user. Logout blacklists the refresh token.

## Tests and checks

Backend, from `backend/` with the virtual environment active:

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

Current backend suite: 67 tests, including security tests for auth boundaries, cross-user access, token revocation, password reset reuse, upload validation, request limits, and security headers.

The Codeforces mapping also has live API validation: solved counts, per-rating counts, problem metadata, and first-solve timestamps are compared with the official API. A full live API audit covers authentication, cross-user isolation, SQL-injection input, token tampering, upload spoofing, page-size limits, CORS, and account deletion.

Frontend, from `frontend/`:

```powershell
npm run typecheck
npm run lint
npm run test
npm run build
```

Current frontend suite: 24 tests. `npm run test` uses Vitest and runs without a backend or database.

## Project structure

```text
backend/
  config/                 settings, URLs, WSGI
  apps/accounts/          user, profile, preferences, auth views
  apps/problems/          problems, attempts, statuses
  apps/contests/          contests, rating history, discovery
  apps/goals/             goals and progress logs
  apps/reviews/           SM-2 scheduling, queue, stats
  apps/integrations/      platform accounts, Codeforces client, import
  apps/notifications/     in-app notifications
  apps/core/              overview, analytics, search, export, seeding
frontend/
  src/app/                App Router pages and layouts
  src/components/         shell, charts, forms, UI primitives
  src/lib/                API client, auth, theme, i18n, formatting, types
  src/**/*.test.ts(x)     Vitest suites
```

## Themes and localization

- Dark theme uses near-black surfaces with a single emerald accent. Light theme uses neutral white surfaces with green data accents. Cards use flat surfaces and thin dividers instead of gradients and glow effects.
- All colors are CSS variables in `frontend/src/app/globals.css`. Charts read the same tokens, so they follow the active theme.
- The dashboard uses one summary strip for headline numbers, then grouped chart and activity sections. Numbers use tabular formatting and localized digits.
- The language switcher sets `lang` and `dir` on the root element, loads Vazirmatn for Persian, and stores the choice locally and in the profile.
- Numbers, percentages, and dates use `Intl` with `en-US` or `fa-IR`. Persian uses the Solar Hijri calendar.

## Reminders and schedules

- Email reminders for due reviews and for contests that start in the next 24 hours are sent by a command, not by a timer inside Django.
- Run `python manage.py send_reminders --dry-run` to count the messages. Run it without `--dry-run` to send them.
- Schedule the command on Windows with Task Scheduler, or with cron on a server. Once an hour is enough.
- Only users who turned on email notifications receive mail. The same reminder is not sent again within 12 hours.
- Locally the console email backend prints messages in the backend terminal until SMTP values are set in `backend/.env`.

## Control center (admin)

- The control center is a private admin site at `http://127.0.0.1:8000/control-panel/`. Set `ADMIN_URL_PATH` in `backend/.env` to use another path.
- Only superusers can open it. A normal account, or a staff account that is not a superuser, is sent back to the sign-in page.
- After 5 failed sign-ins from one IP address, the sign-in page is blocked for 15 minutes.
- It manages every account and its data: users, profiles, problems, goals, contests, reviews, integrations, and notifications.
- Create or reset an admin account with `python manage.py createsuperuser`, or reset the password of an existing one with `python manage.py changepassword <email>`.
- Never make a normal user a superuser. Do not share the admin email or password.

## Security notes

Implemented protections:

- Every data route requires a valid access token. Each queryset is filtered by the authenticated user, so records cannot be read or changed across accounts.
- Changing or resetting a password blacklists all outstanding refresh tokens for that account. Existing access tokens expire within 15 minutes.
- Logout blacklists the refresh token and rejects tokens that belong to another user.
- Password reset tokens are single use and become invalid after the password changes. Account existence is not revealed.
- Avatar uploads are limited to 5 MB, checked as real JPEG, PNG, or WebP images, and stored with a server-generated filename and extension. Client filenames cannot choose the stored type.
- Bulk problem actions accept at most 500 IDs. Manual imports accept at most 500 items with 30 topics each. Rating history is read only.
- Login, registration, password reset, and platform sync have rate limits.
- API responses set `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, and `Cross-Origin-Opener-Policy`. The Next.js app sets the same frame, sniffing, referrer, and permissions headers.
- Production settings enable HTTPS redirect, HSTS, secure cookies, and an explicit `DJANGO_ALLOWED_HOSTS`.

Limits and deployment advice:

- Never commit `.env` or `.env.local`.
- Tokens are stored in `localStorage` for persistence. This is practical for a local tool but does not protect tokens from a same-origin XSS attack. A public deployment should consider HttpOnly cookies or a backend-for-frontend.
- Access tokens stay valid until they expire (15 minutes). Logout blacklists only the refresh token. A denylist or short-lived sessions are needed for immediate access-token revocation.
- Use HTTPS, `DJANGO_DEBUG=False`, strong secrets, narrow `DJANGO_ALLOWED_HOSTS`, and exact CORS origins in production.
- Throttling is enabled: 120 requests/hour anonymous, 3000/hour authenticated, 20/minute auth, 10/hour registration, 12/hour sync.
- The console email backend prints reset links to the terminal. Configure SMTP before public use.
- Registration does not verify email ownership. Add verification before a public launch.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `connection refused` on port 5432 | Start the PostgreSQL Windows service and check `POSTGRES_*` values |
| CORS error in the browser | Add the exact frontend origin to `CORS_ALLOWED_ORIGINS`, or keep `DEBUG=True` |
| Frontend shows "Cannot reach the CODEPULSE server" | Start the backend and check `NEXT_PUBLIC_API_URL` |
| Password reset email missing | Look in the backend terminal; the console backend does not send real email |
| `DJANGO_SECRET_KEY` error | Set a unique key of 50+ characters in `backend/.env` |
| Demo login fails | Run `python manage.py seed_demo` |
| Port 3000 in use | Run `npm run dev -- -p 3001` and add that origin to `CORS_ALLOWED_ORIGINS` |
