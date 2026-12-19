# Vercel deployment

This setup runs CODEPULSE on free plans where possible:

- Frontend: Next.js on Vercel Hobby.
- Backend: Django on Vercel Functions with Python 3.12.
- Database: Neon Free PostgreSQL.
- Email: Resend SMTP on port `2587`.
- Media storage: S3-compatible object storage for persistent avatar uploads (for example Cloudflare R2 or Backblaze B2). It is optional for deployment; without S3 settings, uploads use temporary `/tmp` storage.

Vercel Functions sleep per request, not for a fixed 15-minute idle period. The first request after some time can have a short cold start. You do not need an uptime monitor.

## Free-plan limits and costs

- Vercel Hobby is free and does not need a card. It is for personal, non-commercial projects.
- Vercel Functions have a read-only filesystem except for temporary `/tmp` storage. Local development stores files on disk under `backend/media`. Production uses S3-compatible object storage when configured. If S3 settings are missing, Django logs a warning and falls back to `/tmp/codepulse-media`; uploaded avatars can disappear when a function instance stops.
- Neon Free has 100 CU-hours per project each month. Its compute sleeps after 5 minutes without queries and wakes in a few hundred milliseconds. Do not keep the database awake with health checks.
- Resend's `onboarding@resend.dev` sender can send only to the Resend account owner. Verify a domain in Resend before sending email to other users.
- Vercel blocks outbound port 25 only. Resend port `2587` is allowed.
- Migrations run during the Vercel build. Use the Neon direct connection string for `DATABASE_URL_UNPOOLED` when you can.

## Avatar storage (required in production)

The application code does not require a paid storage plan. It supports any S3-compatible bucket. Small avatar files (5 MB maximum) usually fit inside free provider allowances. Check current provider pricing and limits before you sign up. Extra storage, operations, or egress above the free allowance can cost money.

| Provider | Free allowance to check | Setup notes |
| --- | --- | --- |
| Cloudflare R2 | 10 GB-month storage, 1 million Class A operations, 10 million Class B operations each month, free egress | Requires a Cloudflare account and R2 subscription checkout. Endpoint: `https://<ACCOUNT_ID>.r2.cloudflarestorage.com`. Region: `auto`. Use a public custom domain or the `r2.dev` public URL as `DJANGO_S3_CUSTOM_DOMAIN`. Cloudflare recommends custom domains for production; `r2.dev` is for non-production use. |
| Backblaze B2 | First 10 GB of storage free; free egress up to 3x average monthly stored data | Create a bucket and an application key (do not use the master key). Endpoint: `https://s3.<region>.backblazeb2.com`. Region: your account region, for example `us-west-004`. Make the bucket public. `DJANGO_S3_CUSTOM_DOMAIN` is optional; you can set `<endpoint-host>/<bucket-name>` for a stable path-style URL. |
| AWS S3 or another S3-compatible provider | Depends on the provider | Set the endpoint for non-AWS providers. Make objects under `avatars/` publicly readable through a bucket policy, or use a custom domain/CDN. Leave `DJANGO_S3_ENDPOINT_URL` empty for AWS. |

Bucket setup:

1. Create a bucket, for example `codepulse-media`.
2. Allow public read (`GET`) only for objects under `avatars/`. Do not allow public writes.
   - For R2, enable public access with a custom domain or the `r2.dev` public URL.
   - For B2 or S3, make the bucket or the `avatars/*` prefix public and keep writes private.
3. Create a bucket-scoped access key with permission to upload, read, and delete objects under `avatars/` (for example `PutObject`, `GetObject`, and `DeleteObject` on `arn:aws:s3:::<bucket>/avatars/*`). Provider permission names can differ.
4. Set the storage environment variables in the backend Vercel project. See the table in section 2.

No browser CORS rule is required for the bucket. The browser sends avatar uploads to Django, and Django writes to the bucket with server-side credentials. The browser only loads the resulting public image URL in an `<img>` tag.

Local development uses `DJANGO_STORAGE_BACKEND=filesystem` by default when `DJANGO_DEBUG=True`. Files are saved under `backend/media/avatars/` and served at `/media/avatars/...`. Existing avatar upload, delete, and profile APIs stay the same.

### Existing avatar files

- The database stores relative object keys such as `avatars/<user-id>-<random>.png`. No database migration is needed when you switch storage backends.
- Older Vercel deployments stored uploads in `/tmp`, so those files were temporary and may already be gone.
- If you have existing files on a persistent disk, make a backup first. Copy `backend/media/avatars/` into the bucket under the same `avatars/` prefix, keeping filenames unchanged. For example, with AWS CLI and an S3-compatible endpoint: `aws s3 sync backend/media/avatars s3://<bucket>/avatars --endpoint-url <endpoint>`. Verify old and new avatar URLs and images before you delete any source file or backup.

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
6. Create the storage bucket and key as described above.
7. Add these environment variables for **Production**:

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
| `DJANGO_STORAGE_BACKEND` | `s3` |
| `DJANGO_S3_BUCKET` | Your bucket name, for example `codepulse-media` |
| `DJANGO_S3_REGION` | `auto` for Cloudflare R2, or your provider region such as `us-west-004` for Backblaze B2 |
| `DJANGO_S3_ENDPOINT_URL` | Your provider endpoint, for example `https://<ACCOUNT_ID>.r2.cloudflarestorage.com` or `https://s3.us-west-004.backblazeb2.com`. Leave empty for AWS S3 |
| `DJANGO_S3_ACCESS_KEY_ID` | Bucket access key ID |
| `DJANGO_S3_SECRET_ACCESS_KEY` | Bucket secret access key |
| `DJANGO_S3_CUSTOM_DOMAIN` | Public host for avatar URLs, optionally with a bucket path. Example: `pub-xxxxx.r2.dev`, `cdn.example.com`, or `s3.us-west-004.backblazeb2.com/codepulse-media`. No `https://` and no trailing `/`. Required in practice for R2 public URLs; optional for B2/AWS if the endpoint URL is public |
| `DJANGO_EMAIL_BACKEND` | `django.core.mail.backends.smtp.EmailBackend` |
| `DJANGO_EMAIL_HOST` | `smtp.resend.com` |
| `DJANGO_EMAIL_PORT` | `2587` |
| `DJANGO_EMAIL_USER` | `resend` |
| `DJANGO_EMAIL_PASSWORD` | Your Resend API key |
| `DJANGO_EMAIL_USE_TLS` | `True` |
| `DJANGO_DEFAULT_FROM_EMAIL` | `onboarding@resend.dev` |
| `AUTO_SYNC_MIN_INTERVAL_MINUTES` | `10` |
| `UPCOMING_CONTEST_SYNC_HOURS` | `12` (optional) |
| `UNVERIFIED_ACCOUNT_GRACE_HOURS` | `72` (optional) |

Do not add `https://` or a trailing `/` to `DJANGO_ALLOWED_HOSTS`. Do not add a trailing `/` to origins. Do not add `https://` or a trailing `/` to `DJANGO_S3_CUSTOM_DOMAIN`. Do not add a trailing `/` to `DJANGO_S3_ENDPOINT_URL`. If the frontend URL is not known yet, use a temporary valid origin such as `https://example.vercel.app`, then update it after the frontend deploys.

`AUTO_SYNC_MIN_INTERVAL_MINUTES=10` skips auto-sync for an account that synced in the last 10 minutes. The auto-sync endpoint also has a fixed per-user limit of `12/hour`. This limit is set in backend settings and is not an environment variable.

Generate a secret key with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

8. Click **Deploy**.
9. Wait for the build to finish. Copy the real backend URL from the project page.
10. If the real host name differs from `codepulse-api.vercel.app`, update `DJANGO_ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`, then redeploy.

`backend/build.py` applies migrations, runs `collectstatic`, and optionally creates the first admin during the build. Missing or placeholder production settings for host, origin, or frontend URL stop the build with a clear error. Missing S3 or SMTP settings do not stop the build: Django logs a warning and uses temporary local storage or the console email backend.

### Optional: create the first admin account

1. In the backend Vercel project, open **Settings** → **Environment Variables**.
2. Add `ADMIN_EMAIL` and `ADMIN_PASSWORD` for Production. Use a strong password of at least 10 characters.
3. Go to **Deployments**, open the latest deployment menu, and click **Redeploy**.
4. Wait for the build to finish. `backend/build.py` runs `python manage.py create_admin_from_env`.
5. The command creates the admin when it does not exist. If the admin already has a usable password, the command does not replace it. After the admin exists, you can remove `ADMIN_PASSWORD` if you do not want it kept in Vercel.

## 3. Deploy the frontend on Vercel

1. Open [Vercel New Project](https://vercel.com/new) again.
2. Import the same repository.
3. Set **Project Name** to `codepulse-app`.
4. Set **Root Directory** to `frontend`.
5. Keep the framework as Next.js. `frontend/vercel.json` runs `npm ci --no-audit --no-fund` and `npm run build`.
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

Upload a profile photo on the Settings page. Then reload and check that the image loads from your storage host (`DJANGO_S3_CUSTOM_DOMAIN` or the bucket endpoint). Delete the photo and check that it is removed again.

## Manual security action: rotate the Resend API key

The earlier audit found that a Resend API key had been pasted into chat. Treat that key as exposed. This repository cannot revoke or replace keys. This task stays pending until you complete these steps:

1. Open the Resend dashboard and go to **API Keys**.
2. Find the key used by CODEPULSE and revoke or delete it. If you cannot tell which key was exposed, revoke every old key that may have been used.
3. Create a new API key. Use sending permission only, or the least permission Resend allows. Copy it once.
4. In the Vercel backend project, open **Settings** → **Environment Variables**, then set `DJANGO_EMAIL_PASSWORD` to the new key for Production (and Preview if used). Do not paste the key into chat, code, or Git.
5. In Vercel, open **Deployments**, open the latest deployment menu, and click **Redeploy**.
6. Test password reset with a real account and confirm the email arrives. Check Vercel function logs for SMTP errors if it does not. Do not print the key in logs or reports.

Mark this task complete only after the old key is revoked and the replacement works.

## Resend email notes

- SMTP host: `smtp.resend.com`
- Port: `2587` with STARTTLS (`DJANGO_EMAIL_USE_TLS=True`)
- Username: `resend`
- Password: the Resend API key
- Sender: `onboarding@resend.dev` works only for the Resend account owner until you verify a domain in Resend. After verifying a domain, change `DJANGO_DEFAULT_FROM_EMAIL` in Vercel to an address on that domain and redeploy.
- Key rotation: see **Manual security action: rotate the Resend API key** above.

## Production readiness status

### Completed and automatically verified in the repository

- Frontend production build validation for `NEXT_PUBLIC_API_URL`.
- Backend production settings validation for secret key, allowed hosts, CORS, CSRF, frontend URL, SMTP settings, and S3-compatible storage settings.
- Avatar uploads use the local filesystem in development and S3-compatible object storage in production when configured. Without S3 settings, production falls back to temporary local storage. The upload/delete API and profile response fields stay unchanged.
- Deployment configs use `backend/build.py` for migrations, static file collection, and optional admin creation, and `frontend/vercel.json` for `npm ci` and `npm run build`.
- Automated frontend and backend test suites cover local avatar upload, storage configuration validation, and stable public avatar URL generation.

### Requires manual configuration

- Set all backend and frontend Vercel environment variables listed in this guide.
- Create the S3-compatible bucket, public read access for `avatars/*`, and a bucket-scoped access key.
- Confirm `NEXT_PUBLIC_API_URL`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`, `FRONTEND_URL`, and `DJANGO_ALLOWED_HOSTS` match the real Vercel project URLs.
- Redeploy the backend after environment variable changes.

### Requires external account credentials

- Vercel project access to inspect or change environment variables and trigger deployments.
- Neon database URLs and access to the production database.
- S3-compatible storage account and bucket credentials.
- Resend account access to revoke the exposed key and create a new key.

These credentials were not available to the repository audit, so the matching live services were not changed or tested.

### Known limitations

- A live Vercel deployment, live S3 upload, and live Resend email delivery must be checked after configuration. Local tests do not prove those external services work.
- Auth stores JWT tokens in `localStorage`. This does not protect tokens from same-origin XSS.
- Logout blacklists the refresh token, but an access token stays valid until it expires (15 minutes).
- Rate limits use Django's local-memory cache. In a multi-instance or serverless deployment, each instance has its own counters. The auto-sync limit is `12/hour` per user in each instance.
- Registration does not verify email ownership.
- Replacing an avatar does not delete the previous object from storage. Delete avatar does remove the current object.

### Future architectural improvements

- Move authentication to HttpOnly, Secure, SameSite cookies and update the frontend auth client as one separate migration.
- Use a shared cache (for example Redis) if rate limits must apply across multiple instances or workers.
- Add an access-token denylist if immediate logout revocation is required.
- Add cleanup of replaced avatar objects if storage growth becomes a concern.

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

Keep backups outside the repository. Never run destructive SQL or delete avatar files without a verified backup.
