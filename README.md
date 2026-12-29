# CODEPULSE

**English** | [فارسی](README%28persian%29.md)

CODEPULSE is a competitive-programming progress workspace. Track problems, contests, goals, and spaced reviews. Read real analytics from your own records and train with daily practice, learning paths, 1v1 battles, tournaments, teams, and leaderboards. The interface supports English and Persian with right-to-left layout.

The repository has two apps:

- `backend/` — Django REST API with PostgreSQL, JWT auth, and 13 domain apps.
- `frontend/` — Next.js App Router UI with dark/light themes and English/Persian localization.

No Docker is used. The commands below run on native Windows 11 with Git Bash or PowerShell.

## Architecture

- Backend entry point: `backend/config/wsgi.py` (Vercel Functions in production).
- REST API prefix: `/api/`.
- Admin control panel: `/control-panel/` by default (`ADMIN_URL_PATH`). Only superusers can open it.
- Authentication: JWT access token (15 minutes) plus rotating/blacklisting refresh token (7 days). Each API view filters data by the authenticated user.
- Database: PostgreSQL via `DATABASE_URL` or separate `POSTGRES_*` values.
- Static files: WhiteNoise with compressed manifest storage. Avatar uploads use local disk under `MEDIA_ROOT` in development and S3-compatible object storage in production when S3 settings are configured.
- Frontend: Next.js App Router, client-side API calls to `NEXT_PUBLIC_API_URL`.
- Background work is command-based, not an in-process scheduler. Automatic Codeforces sync runs from app requests; reminders run from a management command.

### Backend modules (`backend/apps/`)

| App | Responsibility |
| --- | --- |
| `accounts` | Custom email user, profile, avatar, preferences, registration, JWT login, logout, password change/reset, data export, public profile, account deletion |
| `core` | Overview dashboard, analytics, today's plan, daily and period recaps, recap PNG card, global search, health endpoint, reminders command, export helpers, demo seed command |
| `problems` | Problem library, statuses, notes, ratings, bulk actions, attempts, review scheduling |
| `goals` | Practice/rating/topic/contest/review/general goals and progress logs |
| `reviews` | SM-2 spaced repetition queue, focus reviews, completion ratings, retention stats |
| `contests` | Contest history, upcoming contests, ratings, calendar export, live Codeforces contest discovery |
| `integrations` | Platform accounts, Codeforces sync/client, manual JSON import, verification challenges, sync records |
| `notifications` | In-app notifications and notification preferences |
| `groups` | Private groups with invite codes and group leaderboards |
| `daily` | Three-stage daily practice: Workout, Challenger, optional Bonus |
| `learning` | Learning paths, enrollment, topic progress, checkpoints |
| `competition` | 1v1 battles and Elo ratings, matchmaking queue, tournaments and trophies, teams, team competitions, leaderboard, admin competition settings |
| `friends` | Friend requests, friend list, user search, removal |

### Frontend structure (`frontend/src/`)

- `app/` — App Router pages, layouts, and styles.
- `components/` — shell (topbar, sidebar), auth shell, charts, forms, UI primitives.
- `lib/` — API client, auth context, i18n, formatting, types, theme helpers.
- `**/*.test.ts(x)` — Vitest suites.

### Installed dependencies

Backend (`backend/requirements.txt`):

- Django 5.2
- Django REST Framework, SimpleJWT, django-cors-headers, django-filter
- django-environ
- django-storages[s3] with boto3 (S3-compatible avatar storage)
- drf-spectacular
- psycopg[binary] 3.2
- Pillow 13
- Gunicorn 23
- WhiteNoise 6.8

Frontend (`frontend/package.json`):

- Runtime: Next.js 16, React 19, TypeScript 5.7, Tailwind CSS 4, Lucide React, local SVG charts, Fontsource Inter and Vazirmatn
- Development/test: ESLint 9 with `eslint-config-next`, Vitest 5, Testing Library, jsdom

## Features

| Area | What works |
| --- | --- |
| Dashboard | Solved count from the Codeforces profile, current/max rating, streak, solved-by-rating chart, 365-day heatmap, rating chart, topic mastery, recent activity, upcoming contests, active goals, recommendations, today's plan |
| Today's plan | Four daily items from due reviews, weak topics, and an active rating goal. Stable for one day; a problem can be marked solved from the plan |
| Problem explorer | Search, filter by platform/status/difficulty/official rating, sort, paginate, add/edit/delete, notes, attempt history, bulk actions, bookmarks |
| Contests | Add/edit upcoming and past contests, rank and rating changes, problem breakdown, live Codeforces discovery, countdown, `.ics` calendar download |
| Analytics | Acceptance rate, attempts, average/median solving time, difficulty distribution, topic performance, rating progression, weekly/monthly charts, data-driven insights |
| Goals | Practice, rating, topic, contest, review, and general goals with deadlines, progress logs, completion/archive, automatic Codeforces solved-total tracking |
| Reviews | SM-2 scheduling, due queue, focus mode, four completion ratings, intervals/ease/repetitions, 30-day retention stats |
| Integrations | Codeforces connection with real API sync and verification codes; manual JSON import for CodeChef, AtCoder, LeetCode, and Quera; sync history and errors |
| Daily practice | Three stages from the user's records: Workout, Challenger, optional Bonus, with completion, skip, feedback, 14-day history |
| Learning paths | Structured topics, prerequisites, enrollment, progress states, checkpoints, practice problems |
| Battles | Verified Codeforces players, 1v1 invitations, matchmaking queue, deterministically chosen Codeforces problem, submission-based judging, Elo ratings |
| Admin battle settings | Competition settings in the control panel control matchmaking, fixed/average target rating, allowed rating range, and spread |
| Tournaments | Swiss qualification, knockout rounds, third-place match, staff controls, submission verification, permanent trophies |
| Teams | Create/join teams, invitations, roles, join codes, team competitions with scoreboard verification |
| Leaderboard | Global, weekly, monthly, season, friends, and teams categories with achievement points and competitive rating |
| Friends and groups | Friend search/requests/list and private groups with invite codes and leaderboards |
| Recaps | Weekly/monthly progress comparison, strongest/improved topics, records, shareable PNG card |
| Reports and progress | Weak topics report (`/weak-topics`), streak calendar with freezes (`/streak`), weekly summary card on the dashboard |
| PWA | Installable on the website with service worker shell caching; the install button is hidden inside the installed Windows, Linux, and Android apps |
| Settings | Profile/avatar, language/theme, notifications, privacy, public progress page, password change, JSON export, account deletion |
| Accounts | Email registration, JWT login/refresh/logout, password reset by email |
| Interface | Responsive layout, dark/light theme, full English/Persian localization, command palette, notifications |

All figures come from stored records. Sample data exists only when a developer runs an optional seed command in local development.

## Requirements

- Python 3.12 (Vercel uses `backend/.python-version`)
- Node.js 20.9 or newer
- PostgreSQL 16 or newer
- Git Bash or PowerShell on Windows

## Backend setup (local development)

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
- Keep the console email backend for local password-reset testing.

Create the database with pgAdmin or `createdb`:

```powershell
createdb -U postgres codepulse
```

Apply migrations and start the API:

```powershell
python manage.py migrate
python manage.py check
python manage.py createsuperuser
python manage.py runserver
```

Local URLs:

- API base: `http://127.0.0.1:8000/api/`
- Admin control panel: `http://127.0.0.1:8000/control-panel/`
- Swagger UI (staff only): `http://127.0.0.1:8000/api/docs/`
- OpenAPI schema (staff only): `http://127.0.0.1:8000/api/schema/`
- Health check: `http://127.0.0.1:8000/api/health/`

### Database and migrations

- PostgreSQL is required for development and production.
- Use `DATABASE_URL` on managed hosts, or set `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT`, and `POSTGRES_CONN_MAX_AGE`.
- Apply migrations with `python manage.py migrate`.
- Create new migrations with `python manage.py makemigrations` and commit them.
- Check for missing migrations with `python manage.py makemigrations --check --dry-run`.
- Check unapplied migrations with `python manage.py migrate --check`.
- Competition migrations `0003_competitionsetting.py` and `0004_competitionsetting_battle_rating_and_more.py` must be committed and applied.

### Demo data (development only)

Two optional commands create local sample data:

```powershell
python manage.py seed_demo
python manage.py seed_competition_demo
```

Restrictions:

- Both commands refuse to run when `DJANGO_DEBUG=False`.
- They never run automatically during startup, build, migration, or deploy.
- Demo credentials are not in frontend source, translation files, or production JavaScript bundles. The login page does not show demo credentials.
- Demo data is for local development only. Do not create demo accounts in production. If a production database was previously seeded locally, remove the demo account before launch.
- `seed_demo` refuses to add sample records to an account with a live platform connection.

## Frontend setup (second terminal)

```powershell
cd frontend
Copy-Item .env.example .env.local
npm install
npm run dev
```

Open `http://localhost:3000`.

`NEXT_PUBLIC_API_URL` must point at the API base, including `/api`, for example `http://127.0.0.1:8000/api`.

## Environment variables

### Backend (`backend/.env` or host environment)

Local development values are listed in `backend/.env.example`. Production values must be set in the Vercel project environment (see `deploy/vercel/README.md`).

| Variable | Purpose |
| --- | --- |
| `DJANGO_SECRET_KEY` | Required. Signing key. In production it must be at least 50 characters and must not start with `django-insecure-` or contain placeholder words |
| `DJANGO_DEBUG` | `True` locally, `False` in production |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated API hosts. Required and explicit in production; `*` is rejected |
| `DATABASE_URL` | Optional managed database URL; replaces the separate `POSTGRES_*` values |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT` | Local/separate database connection |
| `POSTGRES_CONN_MAX_AGE` | Persistent connection seconds, default 60 |
| `CORS_ALLOWED_ORIGINS` | Comma-separated exact frontend origins, no trailing slash. Required in production; `*` is rejected and must include the `FRONTEND_URL` origin |
| `CORS_ALLOWED_ORIGIN_REGEXES` | Extra origin patterns. In debug, localhost ports are allowed by default |
| `CSRF_TRUSTED_ORIGINS` | Comma-separated exact trusted origins, no trailing slash. Required in production; `*` is rejected |
| `DJANGO_TIME_ZONE` | Server time zone, default `UTC` |
| `FRONTEND_URL` | Public frontend base URL used in password-reset and reminder links. Required in production; localhost default is only used when `DJANGO_DEBUG=True` |
| `DJANGO_EMAIL_BACKEND` | Console backend locally. In production, SMTP is used when all SMTP variables are set; otherwise the console backend is used as a fallback |
| `DJANGO_EMAIL_HOST` | SMTP host. Required in production |
| `DJANGO_EMAIL_PORT` | SMTP port, default 587. Required in production |
| `DJANGO_EMAIL_USER` | SMTP username. Required in production |
| `DJANGO_EMAIL_PASSWORD` | SMTP password or app password. Required in production |
| `DJANGO_EMAIL_USE_TLS` | `True` by default |
| `DJANGO_DEFAULT_FROM_EMAIL` | From address. Required in production |
| `ADMIN_URL_PATH` | Admin control-panel path, default `control-panel` |
| `DJANGO_STORAGE_BACKEND` | `filesystem` for local development (default when `DJANGO_DEBUG=True`); `s3` is required in production |
| `DJANGO_S3_BUCKET` | S3-compatible bucket name for avatars. Required in production |
| `DJANGO_S3_REGION` | Bucket region, for example `auto` for Cloudflare R2 or `us-west-004` for Backblaze B2. Required in production |
| `DJANGO_S3_ENDPOINT_URL` | S3-compatible endpoint, for example `https://<ACCOUNT_ID>.r2.cloudflarestorage.com`; omit for AWS S3 |
| `DJANGO_S3_ACCESS_KEY_ID` | Bucket access key ID. Required in production |
| `DJANGO_S3_SECRET_ACCESS_KEY` | Bucket secret access key. Required in production |
| `DJANGO_S3_CUSTOM_DOMAIN` | Optional public host for avatar URLs, with optional bucket path. No `https://` and no trailing `/`. See `deploy/vercel/README.md` |
| `DJANGO_MEDIA_ROOT` | Local development upload directory, default `backend/media`. Ignored when `DJANGO_STORAGE_BACKEND=s3` |
| `CODEFORCES_API_BASE` | Codeforces API base, default `https://codeforces.com/api` |
| `CODEFORCES_PROFILE_BASE` | Profile mirror base, default `https://codeforces.me/profile` |
| `AUTO_SYNC_MIN_INTERVAL_MINUTES` | Minimum automatic sync interval, default 0 locally, 10 in the production setup |
| `UNVERIFIED_ACCOUNT_GRACE_HOURS` | Hours before an unverified account is removed, default 72 |
| `UPCOMING_CONTEST_SYNC_HOURS` | Upcoming contest refresh interval, default 12 |

When `DJANGO_DEBUG=False`, Django fails at startup with `ImproperlyConfigured` if:

- `DJANGO_SECRET_KEY` is empty, short, uses the development prefix, or contains a placeholder;
- `DJANGO_ALLOWED_HOSTS` is empty, lists no hosts, or contains `*`;
- `CORS_ALLOWED_ORIGINS` or `CSRF_TRUSTED_ORIGINS` is missing, invalid, contains `*`, ends with `/`, or lacks the `FRONTEND_URL` origin (CORS);
- `FRONTEND_URL` is missing or is not a full `http://` or `https://` URL;
- `DJANGO_EMAIL_BACKEND` is not the SMTP backend, or SMTP host/user/password/from-email values are missing or placeholders;
- `DJANGO_EMAIL_PORT` is less than 1;
- `DJANGO_STORAGE_BACKEND` is not `s3`, or `DJANGO_S3_BUCKET`, `DJANGO_S3_REGION`, `DJANGO_S3_ACCESS_KEY_ID`, or `DJANGO_S3_SECRET_ACCESS_KEY` is missing or a placeholder;
- `DJANGO_S3_ENDPOINT_URL` is not a valid http(s) URL or ends with `/`;
- `DJANGO_S3_CUSTOM_DOMAIN` includes a scheme, credentials, a query/fragment, whitespace, or starts or ends with `/`. An optional bucket path inside the value is allowed.

### Frontend (`frontend/.env.local` or build environment)

| Variable | Purpose |
| --- | --- |
| `NEXT_PUBLIC_API_URL` | Required at build time for production. Full REST API base URL including `/api`, for example `https://api.example.com/api`. The production build fails if it is missing, invalid, not `http(s)`, or contains credentials |

Notes:

- `NEXT_PUBLIC_*` values are embedded in the browser bundle. Never put secrets or private tokens there.
- Set `NEXT_PUBLIC_API_URL` in the hosting provider's environment before running `npm run build` and deploy the built app. Local development falls back to `http://127.0.0.1:8000/api` only when the variable is not set.
- If `NEXT_PUBLIC_API_URL` changes, rebuild the frontend. Restarting a build without the variable fails rather than silently using localhost.

## Production configuration

### Backend (Vercel Functions)

The backend deploys as a Django app on Vercel Functions. The Vercel project uses Root Directory `backend`. `backend/vercel.json` runs `python build.py` during the build. `backend/build.py` applies migrations, collects static files, and creates the first admin when `ADMIN_EMAIL` and `ADMIN_PASSWORD` are set. The full step-by-step guide is in [`deploy/vercel/README.md`](deploy/vercel/README.md).

Use Neon Free PostgreSQL for `DATABASE_URL`. Set these environment variables in the Vercel backend project for Production:

- `DJANGO_DEBUG=False`
- `DJANGO_SECRET_KEY` (random value of at least 50 characters)
- `DATABASE_URL` from Neon Free PostgreSQL (pooled connection string)
- `DATABASE_URL_UNPOOLED` from Neon (direct connection string, optional but recommended for migrations)
- `DJANGO_ALLOWED_HOSTS` = public Vercel backend hostname
- `CORS_ALLOWED_ORIGINS` = public frontend origin
- `CSRF_TRUSTED_ORIGINS` = backend origin plus frontend origin (so the admin panel can log in)
- `FRONTEND_URL` = public frontend origin
- `DJANGO_EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`, `DJANGO_EMAIL_HOST=smtp.resend.com`, `DJANGO_EMAIL_PORT=2587`, `DJANGO_EMAIL_USER=resend`, `DJANGO_EMAIL_PASSWORD`, `DJANGO_EMAIL_USE_TLS=True`, `DJANGO_DEFAULT_FROM_EMAIL`
- `ADMIN_URL_PATH` and optional sync/grace interval settings
- `DJANGO_STORAGE_BACKEND=s3`, `DJANGO_S3_BUCKET`, `DJANGO_S3_REGION`, `DJANGO_S3_ENDPOINT_URL`, `DJANGO_S3_ACCESS_KEY_ID`, `DJANGO_S3_SECRET_ACCESS_KEY`, and optional `DJANGO_S3_CUSTOM_DOMAIN` for persistent avatar storage

Vercel Functions do not sleep for 15 minutes like Render Free. They can have a short cold start on the first request. Vercel blocks outbound port 25 only, so Resend port 2587 is allowed. Local development uses `backend/media`. On Vercel, missing S3 settings fall back to temporary storage under `/tmp/codepulse-media`; uploaded avatars can disappear when a function instance stops. Missing S3 or SMTP settings do not stop the build: Django logs a warning and uses temporary local storage or the console email backend. See [`deploy/vercel/README.md`](deploy/vercel/README.md) for provider options, costs, bucket setup, and existing-file migration.

Missing production values stop startup with a clear error.

In production Django enables HTTPS redirect, HSTS (including subdomains and preload), secure session/CSRF cookies, and trusts `X-Forwarded-Proto`.

### Frontend (Vercel)

- Import the repository with Root Directory set to `frontend`. `frontend/vercel.json` runs `npm ci --no-audit --no-fund` and `npm run build`.
- Set `NEXT_PUBLIC_API_URL` to the public Vercel backend base, including `/api`, for example `https://codepulse-api.vercel.app/api`.
- Verify the deployed origin is listed in backend `CORS_ALLOWED_ORIGINS` and backend `CSRF_TRUSTED_ORIGINS`, and `FRONTEND_URL` matches the public frontend URL.
- Do not deploy secrets in `NEXT_PUBLIC_*` variables.

### Validation before deploy

From `backend/` with production environment variables set:

```powershell
python manage.py check
python manage.py check --deploy
python manage.py makemigrations --check --dry-run
python manage.py migrate --check
```

From `frontend/` with `NEXT_PUBLIC_API_URL` set:

```powershell
npm run typecheck
npm run lint
npm test
npm run build
```

## Email configuration and password reset

Local development uses `django.core.mail.backends.console.EmailBackend`: reset emails print in the backend terminal.

Production uses SMTP when `DJANGO_EMAIL_HOST`, `DJANGO_EMAIL_PORT`, `DJANGO_EMAIL_USER`, `DJANGO_EMAIL_PASSWORD`, and `DJANGO_DEFAULT_FROM_EMAIL` are set. If they are missing, the backend falls back to the console backend so the API can start; password reset emails are not delivered until SMTP is configured. The API always returns the same password-reset message so it does not reveal whether an account exists. The reset link uses `FRONTEND_URL` with `/reset-password?uid=...&token=...`.

Reset flow:

1. User submits a registered email at `/forgot-password`.
2. Backend emails a single-use reset link.
3. User opens the frontend reset page and sets a new password.
4. Backend revokes all outstanding refresh tokens for that user.

Reminder emails (`send_reminders` management command) use the same email backend. Run `python manage.py send_reminders --dry-run` to count messages, or without `--dry-run` to send. Schedule it hourly with Task Scheduler or cron. Only users with email notifications enabled receive mail, and the same reminder is not sent again within 12 hours.

## Main API routes

All data routes require a bearer access token unless marked public. Queries are scoped to the authenticated user.

### Accounts and auth

| Route | Purpose |
| --- | --- |
| `POST /api/auth/register/` | Create account |
| `POST /api/token/` | Obtain access and refresh tokens |
| `POST /api/token/refresh/` | Refresh access token |
| `POST /api/auth/logout/` | Blacklist refresh token |
| `GET/PATCH/DELETE /api/auth/profile/` | Read/update account profile, delete account with password |
| `DELETE /api/auth/avatar/` | Remove profile photo |
| `POST /api/auth/change-password/` | Change password |
| `POST /api/auth/password-reset/` | Request reset email |
| `POST /api/auth/password-reset/confirm/` | Set new password |
| `GET /api/auth/export/` | Download all user data as JSON |
| `GET /api/public/profile/{token}/` | Public read-only progress page (when enabled) |

### Dashboard, analytics, and search

| Route | Purpose |
| --- | --- |
| `GET /api/overview/` | Dashboard aggregate |
| `GET /api/analytics/` | Analytics aggregate |
| `GET /api/plan/` | Today's practice plan |
| `GET /api/recaps/`, `/api/recaps/history/`, `/api/recaps/card.png` | Weekly/monthly recaps and shareable PNG |
| `GET /api/search/?q=` | Global search across problems, goals, contests |
| `GET /api/health/` | Public health check |

### Core resources

| Route | Purpose |
| --- | --- |
| `/api/problems/` | Problem CRUD, filters, search, ordering |
| `POST /api/problems/bulk/` | Bulk status, bookmark, or delete |
| `/api/problems/{id}/attempts/` | Attempt list/create |
| `POST /api/problems/{id}/review/` | Schedule problem for review |
| `/api/goals/` | Goal CRUD |
| `POST /api/goals/{id}/progress/` | Log goal progress |
| `/api/reviews/` | Review queue |
| `POST /api/reviews/{id}/complete/` | Submit rating: `again`, `hard`, `good`, `easy` |
| `GET /api/reviews/stats/` | Queue and retention stats |
| `/api/contests/` | Contest CRUD |
| `GET /api/contests/{id}/problems/` | Per-contest problem breakdown |
| `GET /api/contests/rating_history/` | Rating series |
| `/api/rating-history/` | Full rating history resource (read-only) |
| `GET /api/contests/discover/` | Live Codeforces contests |
| `GET /api/contests/calendar/` | Contests as `.ics` calendar file |
| `/api/notifications/`, `/api/notifications/preferences/` | Notifications and preferences |
| `/api/groups/` | Private group CRUD, invite code, leaderboard |
| `GET /api/integrations/` | Platform catalog and accounts |
| `POST /api/integrations/auto-sync/` | Sync connected platforms when the app loads |
| `POST /api/integrations/sync/` | Sync one Codeforces account now |
| `POST /api/integrations/import/` | Manual JSON import |
| `GET /api/integrations/{id}/records/` | Sync history for one platform account |

### Daily, learning, and competition

| Route | Purpose |
| --- | --- |
| `GET /api/daily/`, `POST /api/daily/{id}/{action}/` | Three-stage daily practice and actions |
| `/api/learning/paths/`, `/api/learning/paths/{slug}/`, `.../enroll/` | Learning paths and enrollment |
| `POST /api/learning/topics/{slug}/{action}/` | Topic progress updates |
| `GET /api/learning/progress/` | Learning progress summary |
| `/api/battles/`, `/api/battles/opponents/`, `/api/battles/{id}/`, `/api/battles/{id}/{action}/` | Battles, invitations, ready/verify/forfeit actions |
| `/api/matchmaking/` | Battle matchmaking queue and random-battle switch |
| `/api/tournaments/`, `/api/tournaments/{slug}/`, `/api/tournaments/{slug}/{action}/` | Tournament list/detail/actions (register, withdraw, start, close-round) |
| `POST /api/tournaments/{slug}/matches/{id}/verify/` | Verify match result |
| `GET /api/trophies/` | Tournament trophies |
| `GET /api/leaderboard/` | Leaderboards by category |
| `/api/teams/`, `/api/teams/candidates/`, `/api/teams/join-code/`, `/api/teams/{slug}/`, `/api/teams/{slug}/{action}/`, `/api/teams/{slug}/members/{user_id}/` | Teams, invitations, members, join codes |
| `/api/team-invitations/{id}/{action}/` | Accept/decline team invitations |
| `/api/team-competitions/`, `/api/team-competitions/{slug}/`, `/api/team-competitions/{slug}/{action}/` | Team competitions and score verification |
| `/api/friends/`, `/api/friends/search/`, `/api/friends/request/`, `/api/friends/requests/{id}/{action}/`, `/api/friends/{user_id}/` | Friends and friend requests |

Admin schema/docs routes `/api/schema/` and `/api/docs/` require an authenticated staff user.

## Control center (admin)

- Private admin site at `/control-panel/` (change with `ADMIN_URL_PATH`). Only superusers can open it; a normal account or non-superuser staff account is sent back to sign-in.
- After 5 failed sign-ins from one IP address, sign-in is blocked for 15 minutes.
- Manages accounts, profiles, problems, goals, contests, reviews, integrations, notifications, competition content, and competition settings.
- Competition settings include the matchmaking switch and battle problem rating mode, fixed rating, min/max range, and spread. Battle problem selection is deterministic: closest to target inside the range.
- Create or reset an admin with `python manage.py createsuperuser` or `python manage.py changepassword <email>`.
- Never share admin credentials or make normal users superuser.

## Platform integrations

| Platform | Method | Notes |
| --- | --- | --- |
| Codeforces | Automatic sync with official public API and profile verification | Imports solved problems, official rating/tags, first-solve time, rated contests, contest problem breakdown, and rating history. Solved totals on every page use the synced problem records, so they match the activity charts. The profile counter is kept only as sync metadata. Paginated, deduplicated, cached, rate-limited |
| CodeChef | Manual JSON import | No supported public API; handle stored for reference |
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

The importer skips duplicates by platform and external ID, reports created/updated counts, and does not invent missing fields.

## Tests and checks

Backend, from `backend/` with the virtual environment active:

```powershell
python manage.py check
python manage.py check --deploy
python manage.py makemigrations --check --dry-run
python manage.py migrate --check
python manage.py test
pip-audit
```

- `manage.py check --deploy` must be run with production-style environment variables for meaningful results.
- Backend tests cover authentication boundaries, cross-user access, token revocation, password reset reuse, upload validation, request limits, security headers, competition flows, my battle rating settings, production settings validation, and demo seed guards.
- `pip-audit` checks backend Python dependencies for known vulnerabilities.

Frontend, from `frontend/`:

```powershell
npm run typecheck
npm run lint
npm test
npm run build
npm audit --omit=dev
```

- Run `npm run build` with `NEXT_PUBLIC_API_URL` set for production; without it, the production build fails by design.
- `npm test` uses Vitest and runs without a backend or database.
- After the production build, search `frontend/.next/static` to confirm no demo credentials are present.

## Production readiness notes and remaining limits

Implemented protections:

- Every data route requires a valid access token; querysets are scoped to the authenticated user.
- Password change/reset blacklists outstanding refresh tokens; logout blacklists the refresh token and rejects tokens belonging to another user.
- Password reset tokens are single use and invalid after password change; account existence is not revealed.
- Avatar uploads are limited to 5 MB and 40 megapixels, checked as real JPEG/PNG/WebP, stored with server-generated filename/extension.
- Bulk problem actions accept at most 500 IDs; manual imports accept at most 500 items with 30 topics each; rating history is read-only.
- Rate limits are configured for anonymous/authenticated requests and auth/registration/sync/public scopes. The default cache is LocMemCache, so rate limits are per process; use a shared cache such as Redis when running multiple Gunicorn workers.
- API and Next.js responses set frame, sniffing, referrer, and permissions headers. HSTS, HTTPS redirect, secure cookies, and explicit allowed hosts are enabled when `DEBUG=False`.
- Production startup validates secret key, allowed hosts, CORS, CSRF, frontend URL, SMTP settings, and S3-compatible storage settings. Production frontend build validates `NEXT_PUBLIC_API_URL`.
- Avatar uploads use local filesystem storage in development and S3-compatible object storage in production when configured. Without S3 settings, production falls back to temporary local storage. The upload and delete API stays the same.
- Demo commands refuse to run when `DEBUG=False`; demo credentials are absent from frontend source and bundles.

Known limits to review before public launch:

- Tokens are stored in `localStorage` for persistence; this does not protect them from same-origin XSS. Consider HttpOnly cookies or a backend-for-frontend for higher-risk deployments.
- Access tokens remain valid until they expire (15 minutes); logout blacklists only the refresh token. Use short lifetimes or an access-token denylist if immediate revocation is required.
- Registration does not verify email ownership.
- Production SMTP, S3 uploads, and the live Vercel deployment must be tested with real provider accounts before launch.
- Multi-worker rate limits need a shared cache to apply globally. On serverless functions, each instance has its own local-memory rate-limit counters.
- Replacing an avatar leaves the previous object in storage; deleting an avatar removes the current object.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `connection refused` on port 5432 | Start PostgreSQL and check `POSTGRES_*` values |
| `Set DJANGO_ALLOWED_HOSTS...` / CORS / CSRF / SMTP / `FRONTEND_URL` error | Set the missing production variable in the host environment |
| `DJANGO_SECRET_KEY` error | Set a unique key of 50+ characters in `backend/.env` or host environment |
| CORS error in the browser | Add the exact frontend origin (no trailing slash) to `CORS_ALLOWED_ORIGINS`; it must include the `FRONTEND_URL` origin |
| Frontend build fails with `NEXT_PUBLIC_API_URL` error | Set `NEXT_PUBLIC_API_URL` at build time to the full API base URL, including `/api` |
| Frontend shows `Cannot reach the CODEPULSE server` | Start the backend and check `NEXT_PUBLIC_API_URL` |
| Password reset email missing locally | Look in the backend terminal; the console backend does not send real email |
| Demo login fails | Run `seed_demo` in development with `DJANGO_DEBUG=True`; the command refuses production. Do not create demo accounts in production |
| Port 3000 in use | Run `npm run dev -- -p 3001` and add that origin to `CORS_ALLOWED_ORIGINS` |
