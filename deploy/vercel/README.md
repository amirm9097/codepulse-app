# Vercel deployment

This setup runs CODEPULSE on free plans with no credit card:

- Frontend: Next.js on Vercel Hobby.
- Backend: Django on Vercel Functions with Python 3.12.
- Database: Neon Free PostgreSQL.
- Email: Resend SMTP on port `2587`.

Vercel Functions sleep per request, not for a fixed 15-minute idle period. The first request after some time can have a short cold start. You do not need an uptime monitor.

## Free-plan limits you must know

- Vercel Hobby is free and does not need a card. It is for personal, non-commercial projects.
- Vercel Functions have a read-only filesystem except for temporary `/tmp` storage. The backend uses `/tmp/codepulse-media` on Vercel, so uploaded avatars can disappear when a function instance stops. Use object storage if avatars must stay permanent.
- Neon Free has 100 CU-hours per project each month. Its compute sleeps after 5 minutes without queries and wakes in a few hundred milliseconds. Do not keep the database awake with health checks.
- Resend's `onboarding@resend.dev` sender can send only to the Resend account owner. Verify a domain in Resend before sending email to other users.
- Vercel blocks outbound port 25 only. Resend port `2587` is allowed.
- Migrations run during the Vercel build. Use the Neon direct connection string for `DATABASE_URL_UNPOOLED` when you can.

## 1. Create the free database (Neon)

1. Sign up at [Neon](https://console.neon.tech/signup). No card is needed.
2. Create a project in the Frankfurt/EU region.
3. Open **Connect** and copy the **pooled** connection string. It looks like:

   ```text
   postgresql://user:password@ep-xxx-pooler.eu-central-1.aws.neon.tech/neondb?sslmode=require
   ```

4. Also copy the **direct** connection string if Neon shows it. It does not have `-pooler` in the host name. Use it for `DATABASE_URL_UNPOOLED`.
5. Keep both strings private.

## 2. Deploy the backend on Vercel

1. Open [Vercel New Project](https://vercel.com/new).
2. Import the GitHub repository `amirm9097/codepulse-app`.
3. Set **Project Name** to `codepulse-api`.
4. Set **Root Directory** to `backend`.
5. Vercel should detect Django automatically. Do not set a Start Command. `backend/vercel.json` runs `python build.py`.
6. Add these environment variables for **Production**:

| Variable | Value |
| --- | --- |
| `DJANGO_DEBUG` | `False` |
| `DJANGO_SECRET_KEY` | A random value of at least 50 characters |
| `DATABASE_URL` | Your Neon pooled connection string |
| `DATABASE_URL_UNPOOLED` | Your Neon direct connection string, if available |
| `DJANGO_ALLOWED_HOSTS` | Your backend host, for example `codepulse-api.vercel.app` |
| `CORS_ALLOWED_ORIGINS` | Your frontend origin, for example `https://codepulse-app.vercel.app` |
| `CSRF_TRUSTED_ORIGINS` | Both origins separated by a comma: `https://codepulse-api.vercel.app,https://codepulse-app.vercel.app` |
| `FRONTEND_URL` | Your frontend origin, for example `https://codepulse-app.vercel.app` |
| `ADMIN_URL_PATH` | `control-panel` |
| `DJANGO_EMAIL_BACKEND` | `django.core.mail.backends.smtp.EmailBackend` |
| `DJANGO_EMAIL_HOST` | `smtp.resend.com` |
| `DJANGO_EMAIL_PORT` | `2587` |
| `DJANGO_EMAIL_USER` | `resend` |
| `DJANGO_EMAIL_PASSWORD` | Your Resend API key |
| `DJANGO_EMAIL_USE_TLS` | `True` |
| `DJANGO_DEFAULT_FROM_EMAIL` | `onboarding@resend.dev` |
| `AUTO_SYNC_MIN_INTERVAL_MINUTES` | `10` |

Do not add `https://` or a trailing `/` to `DJANGO_ALLOWED_HOSTS`. Do not add a trailing `/` to origins. If the frontend URL is not known yet, use a temporary valid origin such as `https://example.vercel.app`, then update it after the frontend deploys.

Generate a secret key with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

7. Click **Deploy**.
8. Wait for the build to finish. Copy the real backend URL from the project page.
9. If the real host name differs from `codepulse-api.vercel.app`, update `DJANGO_ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`, then redeploy.

`backend/build.py` applies migrations, runs `collectstatic`, and optionally creates the first admin during the build.

### Optional: create the first admin account

1. In the backend Vercel project, open **Settings** → **Environment Variables**.
2. Add `ADMIN_EMAIL` and `ADMIN_PASSWORD` for Production. Use a strong password of at least 10 characters.
3. Go to **Deployments**, open the latest deployment menu, and click **Redeploy**.
4. Wait for the build to finish. `backend/build.py` runs `python manage.py create_admin_from_env`.
5. After the admin exists, you can remove `ADMIN_PASSWORD` if you do not want it kept in Vercel.

## 3. Deploy the frontend on Vercel

1. Open [Vercel New Project](https://vercel.com/new) again.
2. Import the same repository.
3. Set **Project Name** to `codepulse-app`.
4. Set **Root Directory** to `frontend`.
5. Keep the framework as Next.js. `frontend/vercel.json` runs `npm ci` and `npm run build`.
6. Add this environment variable for Production:

   ```text
   NEXT_PUBLIC_API_URL=https://codepulse-api.vercel.app/api
   ```

   Use your real backend host. Include `/api` at the end.

7. Click **Deploy**. Copy the frontend production URL.

## 4. Connect the frontend URL to the backend

Go back to the backend Vercel project and open **Settings** → **Environment Variables**.

Update these variables with the real frontend URL:

- `CORS_ALLOWED_ORIGINS` = `https://your-frontend.vercel.app`
- `CSRF_TRUSTED_ORIGINS` = `https://your-backend.vercel.app,https://your-frontend.vercel.app`
- `FRONTEND_URL` = `https://your-frontend.vercel.app`

Keep the backend origin in `CSRF_TRUSTED_ORIGINS`. The admin panel at `/control-panel/` needs it.

After you change environment variables, go to **Deployments** and click **Redeploy**. Vercel does not apply environment variable changes to the old deployment.

If you change `NEXT_PUBLIC_API_URL` in the frontend project, redeploy the frontend too. Next.js builds this value into the browser files.

Vercel preview deployments have different URLs. Add a preview origin to the backend CORS and CSRF variables only if you need previews to call the API.

## 5. Verify

- Frontend: `https://your-frontend.vercel.app/`
- API health: `https://your-backend.vercel.app/api/health/`
- API ping: `https://your-backend.vercel.app/api/ping/`
- Admin panel: `https://your-backend.vercel.app/control-panel/`

Log in on the frontend and check that the browser network tab shows API requests to `https://your-backend.vercel.app/api/` with no CORS errors.

## Resend email notes

- SMTP host: `smtp.resend.com`
- Port: `2587` with STARTTLS (`DJANGO_EMAIL_USE_TLS=True`)
- Username: `resend`
- Password: the Resend API key
- Sender: `onboarding@resend.dev` works only for the Resend account owner until you verify a domain in Resend. After verifying a domain, change `DJANGO_DEFAULT_FROM_EMAIL` in Vercel to an address on that domain and redeploy.
- The Resend key was pasted into chat earlier. Rotate it in Resend, then update `DJANGO_EMAIL_PASSWORD` in Vercel.

## Local files

- `deploy/vercel-render/secrets.env` and `deploy/vercel/secrets.env` are ignored by Git. They hold local secrets. Do not commit them or paste them into chat.
- `backend/vercel.json` sets the backend build command.
- `backend/build.py` runs migrations, static file collection, and optional admin creation.
- `backend/.python-version` pins Python 3.12.
- `frontend/vercel.json` sets the frontend install and build commands.

## Backup

Neon Free has a short restore history. Make a logical backup from your computer when needed using the Neon connection string:

```bash
pg_dump "postgresql://..." | gzip > codepulse-$(date +%F).sql.gz
```

Keep backups outside the repository.
