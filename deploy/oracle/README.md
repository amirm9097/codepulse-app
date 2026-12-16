# Oracle Cloud Always Free deployment

This setup runs the whole CODEPULSE site on one Ubuntu 24.04 VM:

- PostgreSQL on `127.0.0.1:5432`
- Django API with Gunicorn on `127.0.0.1:8000` (systemd: `codepulse-backend`)
- Next.js frontend on `127.0.0.1:3000` (systemd: `codepulse-frontend`)
- Caddy on ports 80 and 443 with automatic HTTPS (systemd: `caddy`)

The VM stays online 24/7. Oracle Always Free requires a card for identity check, but the Always Free resources are not charged.

## Before the first deploy

1. Create an Oracle Cloud Always Free VM with Ubuntu 24.04.
2. Use an Always Free shape: `VM.Standard.A1.Flex` (2 OCPU, 12 GB) is best for the Next.js build. `VM.Standard.E2.1.Micro` has only 1 GB RAM and the build may run out of memory.
3. Add the public key from `~/.ssh/codepulse_oracle.pub` when you create the VM.
4. Open ingress TCP ports **80** and **443** in the VM's VCN Security List. SSH port **22** must stay open.
5. Put the real values in `deploy/oracle/secrets.env` on this computer. This file is ignored by Git and must never be committed.

The SSH user is usually `ubuntu` for Ubuntu images. The default SSH key path is `~/.ssh/codepulse_oracle`.

## Secrets file

`deploy/oracle/secrets.env` is read locally and copied only to the VM's secure environment file during deploy. The temporary upload is deleted after deploy.

```env
RESEND_API_KEY=re_...
RESEND_FROM_EMAIL=onboarding@resend.dev
# Optional: create or promote the first superuser during deploy.
# ADMIN_EMAIL=you@example.com
# ADMIN_PASSWORD=choose-a-strong-password
```

Resend SMTP values used by the backend:

- Host: `smtp.resend.com`
- Port: `587`
- TLS: on (`DJANGO_EMAIL_USE_TLS=True`)
- Username: `resend`
- Password: the Resend API key (stored as `RESEND_API_KEY`)

**Resend sender limit:** `onboarding@resend.dev` is Resend's test sender. It can send only to the Resend account owner's address. Password reset and reminder emails to other users will fail until you verify a domain in Resend, set `RESEND_FROM_EMAIL` to an address on that domain (for example `noreply@your-domain.com`), and deploy again.

Do not print or share the API key. If a key was ever posted in chat, replace it in Resend, update `secrets.env`, and deploy again.

## Deploy

From the repository root:

```bash
bash deploy/oracle/deploy.sh <VM_IP> <SSH_USER>
```

With no third argument, the public URL is `https://<VM_IP>.sslip.io`. This uses the public `sslip.io` DNS service, so HTTPS works without buying a domain. The `sslip.io` hostname shares a public Let's Encrypt rate limit with other users, so it is best for the first launch. For production, use your own domain. If certificate issue is rate-limited, retry later, use `<VM_IP>.nip.io` as the third argument, or move to your own domain.

With your own domain (the A record must already point to the VM IP):

```bash
bash deploy/oracle/deploy.sh <VM_IP> <SSH_USER> codepulse.example.com
```

The first run takes several minutes. It installs Node.js 22, Python packages, PostgreSQL, Caddy, builds the frontend, runs migrations, and starts the services. It uses `sudo` on the VM; Oracle's default `ubuntu` or `opc` user normally has passwordless sudo.

The script is safe to run again for updates. It keeps the PostgreSQL database, media uploads, generated Django secret key, and database password.

Optional overrides:

```bash
SSH_KEY=/path/to/key SECRETS_FILE=/path/to/secrets.env bash deploy/oracle/deploy.sh <VM_IP> <SSH_USER>
```

## First admin account

The production database starts empty. To create the admin account during deploy, set both `ADMIN_EMAIL` and `ADMIN_PASSWORD` in `deploy/oracle/secrets.env` before running the deploy script. The deploy runs:

```bash
python manage.py create_admin_from_env
```

You can also run that command later on the VM with `ADMIN_EMAIL` and `ADMIN_PASSWORD` set in the environment. To change an existing admin password:

```bash
sudo runuser -u codepulse -- bash -c 'set -a; . /opt/codepulse/env/backend.env; set +a; cd /opt/codepulse/app/backend && /opt/codepulse/venv/bin/python manage.py changepassword you@example.com'
```

## Verify

- Site: `https://<host>/`
- API health: `https://<host>/api/health/`
- Admin panel: `https://<host>/control-panel/`

On the VM:

```bash
sudo systemctl status codepulse-backend codepulse-frontend caddy postgresql
sudo journalctl -u codepulse-backend -n 100 --no-pager
sudo journalctl -u codepulse-frontend -n 100 --no-pager
sudo journalctl -u caddy -n 100 --no-pager
```

If HTTPS fails on the first run, open ingress TCP 80 and 443 in the oracle VCN Security List. For a custom domain, check that DNS resolves to the VM IP. Then run the deploy script again.

## Updates

Run the same deploy command again after code or config changes. It rebuilds the backend environment, frontend, and Django static files, runs migrations, and restarts services.

Changing `PUBLIC_HOST` (for example from the `sslip.io` name to a real domain) also requires a new deploy, because `NEXT_PUBLIC_API_URL` is built into the frontend.

## Backups

PostgreSQL data lives on the VM. Make regular off-VM backups:

```bash
sudo -u postgres pg_dump codepulse | gzip | sudo tee /opt/codepulse/backups/codepulse-$(date +%F).sql.gz >/dev/null
```

Copy the backup file off the VM. Media uploads live in `/opt/codepulse/data/media`; back up that folder too.

## Files

- `deploy.sh`: local upload and remote deploy runner
- `provision.sh`: runs as root on the VM
- `Caddyfile.template`: Caddy reverse proxy and HTTPS config
- `codepulse-backend.service`, `codepulse-frontend.service`: systemd units
- `secrets.env`: local secrets, ignored by Git
