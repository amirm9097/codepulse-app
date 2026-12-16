# Vercel + Render deployment

This setup runs CODEPULSE on free plans:

- Frontend: Next.js on Vercel Hobby.
- Backend: Django API with Gunicorn on Render Free.
- Database: Neon Free PostgreSQL.
- Email: Resend SMTP on port `2587`.

## Free-plan limits you must know

- Render Free sleeps after 15 minutes without inbound traffic and takes about one minute to wake. It has no persistent disk, so uploaded avatars can be lost on a restart or redeploy. Render may restart a free service at any time. Free services cannot use SMTP ports 25, 465, or 587.
- Render Free has 750 instance hours per workspace each month. One service running all month uses about 730 to 744 hours.
- Render Free Postgres expires 30 days after creation and is deleted after a short grace period. That is why this setup uses Neon Free PostgreSQL instead.
- Neon Free has 100 CU-hours per project each month. Its compute sleeps after 5 minutes without queries and wakes in a few hundred milliseconds. One always-on 0.25 CU database would use more than 100 CU-hours, so do not keep the database awake with health checks.
- Resend's `onboarding@resend.dev` sender can send only to the Resend account owner. Verify a domain in Resend before sending email to other users.

## 1. Create the free database (Neon)

1. Sign up at [Neon](https://console.neon.tech/signup). No card is needed.
2. Create a project in the Frankfurt/EU region to match Render's `frankfurt` region.
3. Copy the **pooled** PostgreSQL connection string. It looks like:

   ```text
   postgresql://user:password@ep-xxx-pooler.eu-central-1.aws.neon.tech/neondb?sslmode=require
   ```

4. Keep this string private. It goes into Render as `DATABASE_URL`.

## 2. Deploy the backend on Render

1. Open Render: [Create a new Blueprint](https://dashboard.render.com/blueprint/new?repo=https://github.com/amirm9097/codepulse-app).
2. Connect the GitHub repository `amirm9097/codepulse-app`. Render reads `render.yaml` from the repository root.
3. Enter the required values for the environment variables marked `sync: false`:

   | Variable | Value |
   | --- | --- |
   | `DATABASE_URL` | Your Neon pooled connection string |
   | `DJANGO_ALLOWED_HOSTS` | Your Render hostname, for example `codepulse-api.onrender.com` |
   | `CORS_ALLOWED_ORIGINS` | Your Vercel production origin, for example `https://codepulse-app.vercel.app` |
   | `CSRF_TRUSTED_ORIGINS` | Both origins separated by a comma: `https://codepulse-api.onrender.com,https://codepulse-app.vercel.app` |
   | `FRONTEND_URL` | Your Vercel production origin, for example `https://codepulse-app.vercel.app` |
   | `DJANGO_EMAIL_PASSWORD` | Your Resend API key |

   The exact Render hostname is shown on the Render service page. Change the example names to your real hostnames. Do not add a trailing `/` to any origin.

4. Apply the Blueprint. Render runs `backend/build.sh` as `bash build.sh`, which installs packages, collects static files, applies migrations, and optionally creates the first admin.
5. The blueprint already sets:
   - `DJANGO_EMAIL_HOST=smtp.resend.com`
   - `DJANGO_EMAIL_PORT=2587` (Resend STARTTLS on a port Render Free does not block)
   - `DJANGO_EMAIL_USER=resend`
   - `DJANGO_DEFAULT_FROM_EMAIL=onboarding@resend.dev`

If the Vercel URL is not known yet, use a temporary valid origin such as `https://example.vercel.app` for the three frontend variables, then update them after Vercel creates the project.

### Optional: create the first admin account

Render Free has no shell or one-off jobs. To create the first superuser during a build:

1. In the Render service, open **Environment** and add:
   - `ADMIN_EMAIL`: your admin email.
   - `ADMIN_PASSWORD`: a strong password (at least 10 characters).
2. Click **Manual Deploy** and deploy the latest commit. `backend/build.sh` runs `python manage.py create_admin_from_env` during the build.
3. After the admin exists, you can remove `ADMIN_PASSWORD` from Render if you do not want it kept there. Changing the password later: update `ADMIN_PASSWORD` and note that the command does not replace a usable existing password; use the admin panel password change instead.

## 3. Deploy the frontend on Vercel

1. Open Vercel: [Import the repository](https://vercel.com/new/clone?repository-url=https://github.com/amirm9097/codepulse-app&root-directory=frontend).
2. Set **Root Directory** to `frontend`.
3. Vercel detects Next.js and uses `frontend/vercel.json` (`npm ci` and `npm run build`).
4. Add the environment variable before deploying:

   ```text
   NEXT_PUBLIC_API_URL=https://codepulse-api.onrender.com/api
   ```

   Use your real Render hostname. Include `/api` at the end.
5. Deploy. Vercel gives a production URL such as `https://codepulse-app.vercel.app`.
6. Go back to Render and update `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`, and `FRONTEND_URL` with the exact Vercel production URL. Keep the Render origin in `CSRF_TRUSTED_ORIGINS` so the Django admin panel at `/control-panel/` can log in. Redeploy or restart the Render service after changing environment variables.
7. If you change `NEXT_PUBLIC_API_URL` in Vercel, trigger a new Vercel deployment. Next.js bakes this value into the browser bundle at build time.

Vercel preview deployments have different URLs. Add any preview origin to Render CORS/CSRF only if you need previews to call the backend.

## 4. Keep the Render backend awake

Render Free stops after 15 minutes with no inbound traffic. To avoid the one-minute wake delay:

1. Create a free monitor at [UptimeRobot](https://uptimerobot.com/).
2. Monitor type: HTTP(S).
3. URL: `https://codepulse-api.onrender.com/api/ping/` (use your real Render hostname).
4. Interval: every 5 minutes.
5. Do not monitor `/api/health/` instead. `/api/health/` queries PostgreSQL and would keep Neon awake, which can exceed Neon's 100 CU-hour monthly limit. `/api/ping/` does not touch the database.

This uses about 730 to 744 of Render's 750 free instance hours per month. Render can still restart free services; treat this as a best-effort setup, not a paid production SLA.

## 5. Verify

- Frontend: `https://your-frontend.vercel.app/`
- API health (checks database): `https://codepulse-api.onrender.com/api/health/`
- API ping (no database): `https://codepulse-api.onrender.com/api/ping/`
- Admin panel: `https://codepulse-api.onrender.com/control-panel/`

Log in on the frontend and check that the browser network tab shows API requests to `https://codepulse-api.onrender.com/api/` with no CORS errors.

## Resend email notes

- Resend SMTP host: `smtp.resend.com`
- Port: `2587` with STARTTLS (`DJANGO_EMAIL_USE_TLS=True`)
- Username: `resend`
- Password: the Resend API key
- Sender: `onboarding@resend.dev` works only for the Resend account owner until you verify a domain in Resend. After verifying a domain, change `DJANGO_DEFAULT_FROM_EMAIL` in Render to an address on that domain and deploy again.
- The Resend key was pasted into chat earlier. Rotate it in Resend, then update `DJANGO_EMAIL_PASSWORD` in Render.

## Local files

- `deploy/vercel-render/secrets.env` (ignored by Git) holds the local Resend key. Do not commit it or paste it into chat.
- `render.yaml` is the Render Blueprint.
- `frontend/vercel.json` sets the Vercel install and build commands.

## Backup

Neon Free has a short restore history. Make a logical backup from your computer when needed using the Neon connection string:

```bash
pg_dump "postgresql://..." | gzip > codepulse-$(date +%F).sql.gz
```

Keep backups outside the repository. Uploaded avatars on Render Free are not persistent; back them up separately if you add important media storage later.
