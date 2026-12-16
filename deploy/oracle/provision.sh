#!/usr/bin/env bash
# Provision or update CODEPULSE on an Ubuntu 24.04 Oracle Cloud VM.
# Run as root. Usually called by deploy.sh from a workstation.
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_ROOT="/opt/codepulse"
ENV_DIR="$APP_ROOT/env"
ENV_FILE="$ENV_DIR/backend.env"
ORIGIN=""
SITE_HOST=""
APP_SRC=""
SECRETS_FILE=""

die() { echo "ERROR: $*" >&2; exit 1; }
log() { printf '\n==> %s\n' "$*"; }

cleanup() {
  if [[ -n "$SECRETS_FILE" ]]; then
    rm -f "$SECRETS_FILE" 2>/dev/null || true
  fi
}
trap cleanup EXIT

while [[ $# -gt 0 ]]; do
  case "$1" in
    --origin) ORIGIN="${2:-}"; shift 2 ;;
    --host) SITE_HOST="${2:-}"; shift 2 ;;
    --app-dir) APP_SRC="${2:-}"; shift 2 ;;
    --secrets-file) SECRETS_FILE="${2:-}"; shift 2 ;;
    *) die "Unknown option: $1" ;;
  esac
done

[[ "$EUID" -eq 0 ]] || die "Run this script as root (use sudo)."
[[ -n "$ORIGIN" && "$ORIGIN" =~ ^https://[A-Za-z0-9.-]+$ ]] || die "--origin must look like https://your-host"
[[ -n "$SITE_HOST" && "$SITE_HOST" =~ ^[A-Za-z0-9.-]+$ ]] || die "--host must be a hostname or IP-based host without a path or port"
[[ "$ORIGIN" == "https://$SITE_HOST" ]] || die "--origin must be https://<host> and match --host"
[[ -n "$APP_SRC" && -d "$APP_SRC/backend" && -d "$APP_SRC/frontend" ]] || die "--app-dir is missing backend/ or frontend/"
[[ -n "$SECRETS_FILE" && -f "$SECRETS_FILE" ]] || die "--secrets-file is missing"

read_secret() {
  local key="$1" default_value="${2:-}" line
  line="$(grep -m1 -E "^[[:space:]]*${key}=" "$SECRETS_FILE" | tail -n 1 || true)"
  if [[ -z "$line" ]]; then
    printf '%s' "$default_value"
    return
  fi
  line="${line#*=}"
  line="${line%$'\r'}"
  if [[ "$line" =~ ^\"(.*)\"$ ]]; then
    line="${BASH_REMATCH[1]}"
  elif [[ "$line" =~ ^\'(.*)\'$ ]]; then
    line="${BASH_REMATCH[1]}"
  fi
  printf '%s' "$line"
}

RESEND_API_KEY="$(read_secret RESEND_API_KEY)"
RESEND_FROM_EMAIL="$(read_secret RESEND_FROM_EMAIL onboarding@resend.dev)"
ADMIN_EMAIL="$(read_secret ADMIN_EMAIL)"
ADMIN_PASSWORD="$(read_secret ADMIN_PASSWORD)"

[[ -n "$RESEND_API_KEY" ]] || die "RESEND_API_KEY is missing in secrets.env"
[[ "$RESEND_API_KEY" =~ ^[A-Za-z0-9_-]+$ ]] || die "RESEND_API_KEY has unexpected characters"
[[ "$RESEND_API_KEY" != *change-me* && "$RESEND_API_KEY" != *replace-with* ]] || die "RESEND_API_KEY is still a placeholder"
[[ "$RESEND_FROM_EMAIL" =~ ^[^[:space:]@]+@[^[:space:]@]+$ ]] || die "RESEND_FROM_EMAIL must be a plain email address without spaces"
if [[ -n "$ADMIN_EMAIL" || -n "$ADMIN_PASSWORD" ]]; then
  [[ -n "$ADMIN_EMAIL" && -n "$ADMIN_PASSWORD" ]] || die "Set both ADMIN_EMAIL and ADMIN_PASSWORD, or leave both unset"
  [[ "$ADMIN_EMAIL" =~ ^[^[:space:]@]+@[^[:space:]@]+$ ]] || die "ADMIN_EMAIL must be a valid email address"
fi

log "Installing system packages"
export DEBIAN_FRONTEND=noninteractive
debconf-set-selections <<'EOF'
iptables-persistent iptables-persistent/autosave_v4 boolean true
iptables-persistent iptables-persistent/autosave_v6 boolean true
EOF
apt-get update -y
apt-get install -y \
  ca-certificates curl gnupg openssl debconf \
  build-essential python3 python3-venv python3-dev \
  libpq-dev libjpeg-dev zlib1g-dev \
  postgresql postgresql-contrib iptables-persistent

NODE_MAJOR=0
if command -v node >/dev/null 2>&1; then
  NODE_MAJOR="$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || echo 0)"
fi
if ! [[ "$NODE_MAJOR" =~ ^[0-9]+$ ]] || [[ "$NODE_MAJOR" -lt 20 ]]; then
  log "Installing Node.js 22 LTS"
  curl -fsSL https://deb.nodesource.com/setup_22.x | bash -
  apt-get install -y nodejs
fi

if ! command -v caddy >/dev/null 2>&1; then
  log "Installing Caddy"
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor --yes -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' > /etc/apt/sources.list.d/caddy-stable.list
  chmod o+r /usr/share/keyrings/caddy-stable-archive-keyring.gpg /etc/apt/sources.list.d/caddy-stable.list
  apt-get update -y
  apt-get install -y caddy
fi

MEM_MB="$(awk '/^MemTotal:/ {print int($2 / 1024)}' /proc/meminfo 2>/dev/null || echo 0)"
if [[ "$MEM_MB" =~ ^[0-9]+$ ]] && [[ "$MEM_MB" -lt 2500 ]] && [[ ! -f /swapfile ]]; then
  log "Adding a 2 GB swap file for the low-memory VM"
  fallocate -l 2G /swapfile 2>/dev/null || dd if=/dev/zero of=/swapfile bs=1M count=2048 status=none
  chmod 600 /swapfile
  mkswap /swapfile >/dev/null
  swapon /swapfile
  grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

log "Opening VM firewall ports 80 and 443"
if command -v iptables >/dev/null 2>&1; then
  for port in 80 443; do
    iptables -C INPUT -p tcp --dport "$port" -j ACCEPT 2>/dev/null || iptables -I INPUT 1 -p tcp --dport "$port" -j ACCEPT
  done
  mkdir -p /etc/iptables
  iptables-save > /etc/iptables/rules.v4
  if command -v netfilter-persistent >/dev/null 2>&1; then
    netfilter-persistent save >/dev/null 2>&1 || true
  fi
fi

log "Creating the service user and directories"
groupadd --system codepulse 2>/dev/null || true
if ! id -u codepulse >/dev/null 2>&1; then
  useradd --system --gid codepulse --home-dir "$APP_ROOT" --no-create-home --shell /usr/sbin/nologin codepulse
fi
install -d -o codepulse -g codepulse -m 755 "$APP_ROOT" "$APP_ROOT/data" "$APP_ROOT/data/media" "$APP_ROOT/backups"
install -d -o root -g codepulse -m 750 "$ENV_DIR"

log "Preparing PostgreSQL"
systemctl enable postgresql >/dev/null
systemctl start postgresql
DB_PASSWORD_FILE="$ENV_DIR/db_password"
if [[ -f "$DB_PASSWORD_FILE" ]]; then
  DB_PASSWORD="$(tr -d '\r\n' < "$DB_PASSWORD_FILE")"
else
  DB_PASSWORD=""
fi
if ! [[ "$DB_PASSWORD" =~ ^[A-Fa-f0-9]{32,}$ ]]; then
  DB_PASSWORD="$(openssl rand -hex 24)"
  (umask 077; printf '%s' "$DB_PASSWORD" > "$DB_PASSWORD_FILE")
fi
chmod 600 "$DB_PASSWORD_FILE"

if runuser -u postgres -- psql -tAc "SELECT 1 FROM pg_roles WHERE rolname='codepulse'" | grep -q 1; then
  runuser -u postgres -- psql -v ON_ERROR_STOP=1 -q -c "ALTER ROLE codepulse WITH LOGIN PASSWORD '$DB_PASSWORD';"
else
  runuser -u postgres -- psql -v ON_ERROR_STOP=1 -q -c "CREATE ROLE codepulse WITH LOGIN PASSWORD '$DB_PASSWORD';"
fi
if ! runuser -u postgres -- psql -tAc "SELECT 1 FROM pg_database WHERE datname='codepulse'" | grep -q 1; then
  runuser -u postgres -- createdb -O codepulse codepulse
fi

log "Installing application files in $APP_ROOT/app"
rm -rf "$APP_ROOT/app.new"
cp -a "$APP_SRC" "$APP_ROOT/app.new"
rm -rf \
  "$APP_ROOT/app.new/.git" \
  "$APP_ROOT/app.new/backend/.venv" \
  "$APP_ROOT/app.new/backend/media" \
  "$APP_ROOT/app.new/backend/staticfiles" \
  "$APP_ROOT/app.new/frontend/node_modules" \
  "$APP_ROOT/app.new/frontend/.next"
rm -f \
  "$APP_ROOT/app.new/.env" \
  "$APP_ROOT/app.new/.env.local" \
  "$APP_ROOT/app.new/backend/.env" \
  "$APP_ROOT/app.new/backend/.env.local" \
  "$APP_ROOT/app.new/frontend/.env" \
  "$APP_ROOT/app.new/frontend/.env.local" \
  "$APP_ROOT/app.new/deploy/oracle/secrets.env"
chown -R codepulse:codepulse "$APP_ROOT/app.new"
rm -rf "$APP_ROOT/app"
mv "$APP_ROOT/app.new" "$APP_ROOT/app"

log "Writing production environment"
SECRET_KEY_FILE="$ENV_DIR/django_secret_key"
if [[ -f "$SECRET_KEY_FILE" ]]; then
  DJANGO_SECRET_KEY="$(tr -d '\r\n' < "$SECRET_KEY_FILE")"
else
  DJANGO_SECRET_KEY=""
fi
if ! [[ "$DJANGO_SECRET_KEY" =~ ^[A-Za-z0-9_-]{50,}$ ]]; then
  DJANGO_SECRET_KEY="$(openssl rand -hex 32)"
  (umask 077; printf '%s' "$DJANGO_SECRET_KEY" > "$SECRET_KEY_FILE")
fi
chmod 600 "$SECRET_KEY_FILE"

ENV_TMP="$ENV_FILE.tmp"
(
  umask 027
  {
    printf 'DJANGO_DEBUG=False\n'
    printf 'DJANGO_SECRET_KEY=%s\n' "$DJANGO_SECRET_KEY"
    printf 'DJANGO_ALLOWED_HOSTS=%s,127.0.0.1,localhost\n' "$SITE_HOST"
    printf 'DATABASE_URL=postgres://codepulse:%s@127.0.0.1:5432/codepulse\n' "$DB_PASSWORD"
    printf 'CORS_ALLOWED_ORIGINS=%s\n' "$ORIGIN"
    printf 'CSRF_TRUSTED_ORIGINS=%s\n' "$ORIGIN"
    printf 'FRONTEND_URL=%s\n' "$ORIGIN"
    printf 'DJANGO_EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend\n'
    printf 'DJANGO_EMAIL_HOST=smtp.resend.com\n'
    printf 'DJANGO_EMAIL_PORT=587\n'
    printf 'DJANGO_EMAIL_USER=resend\n'
    printf 'DJANGO_EMAIL_PASSWORD=%s\n' "$RESEND_API_KEY"
    printf 'DJANGO_EMAIL_USE_TLS=True\n'
    printf 'DJANGO_DEFAULT_FROM_EMAIL=%s\n' "$RESEND_FROM_EMAIL"
    printf 'ADMIN_URL_PATH=control-panel\n'
    printf 'AUTO_SYNC_MIN_INTERVAL_MINUTES=10\n'
    printf 'DJANGO_MEDIA_ROOT=%s/data/media\n' "$APP_ROOT"
    printf 'DJANGO_TIME_ZONE=UTC\n'
    printf 'PYTHONUNBUFFERED=1\n'
  } > "$ENV_TMP"
)
chown root:codepulse "$ENV_TMP"
chmod 640 "$ENV_TMP"
mv "$ENV_TMP" "$ENV_FILE"

log "Installing Python dependencies"
if [[ ! -x "$APP_ROOT/venv/bin/python" ]]; then
  runuser -u codepulse -- env HOME="$APP_ROOT" python3 -m venv "$APP_ROOT/venv"
fi
runuser -u codepulse -- env HOME="$APP_ROOT" "$APP_ROOT/venv/bin/pip" install --quiet --upgrade pip
runuser -u codepulse -- env HOME="$APP_ROOT" "$APP_ROOT/venv/bin/pip" install --quiet -r "$APP_ROOT/app/backend/requirements.txt"

run_manage() {
  runuser -u codepulse -- env HOME="$APP_ROOT" bash -c '
    set -a
    . /opt/codepulse/env/backend.env
    set +a
    cd /opt/codepulse/app/backend
    exec /opt/codepulse/venv/bin/python manage.py "$@"
  ' _ "$@"
}

log "Running Django checks, migrations, and static file collection"
run_manage check
run_manage collectstatic --noinput
run_manage migrate --noinput
run_manage check --deploy

if [[ -n "$ADMIN_EMAIL" && -n "$ADMIN_PASSWORD" ]]; then
  log "Creating or updating the admin account"
  runuser -u codepulse -- env HOME="$APP_ROOT" ADMIN_EMAIL="$ADMIN_EMAIL" ADMIN_PASSWORD="$ADMIN_PASSWORD" bash -c '
    set -a
    . /opt/codepulse/env/backend.env
    set +a
    cd /opt/codepulse/app/backend
    exec /opt/codepulse/venv/bin/python manage.py create_admin_from_env
  '
else
  echo "NOTE: ADMIN_EMAIL and ADMIN_PASSWORD are not set in secrets.env. No admin account was created or changed."
fi

log "Installing frontend dependencies and building Next.js"
runuser -u codepulse -- env HOME="$APP_ROOT" NEXT_TELEMETRY_DISABLED=1 NEXT_PUBLIC_API_URL="${ORIGIN}/api" bash -c '
  cd /opt/codepulse/app/frontend
  npm ci --no-audit --no-fund
  npm run build
'

log "Installing systemd services and Caddy configuration"
install -m 644 "$SCRIPT_DIR/codepulse-backend.service" /etc/systemd/system/codepulse-backend.service
install -m 644 "$SCRIPT_DIR/codepulse-frontend.service" /etc/systemd/system/codepulse-frontend.service
sed "s|__ORIGIN__|$ORIGIN|g" "$SCRIPT_DIR/Caddyfile.template" > /etc/caddy/Caddyfile
chmod 644 /etc/caddy/Caddyfile
caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/dev/null

systemctl daemon-reload
systemctl enable codepulse-backend codepulse-frontend caddy >/dev/null
systemctl restart codepulse-backend codepulse-frontend
systemctl restart caddy

log "Checking local services"
BACKEND_OK=0
for _ in $(seq 1 20); do
  if curl -fsS --max-time 5 -H "Host: $SITE_HOST" -H 'X-Forwarded-Proto: https' http://127.0.0.1:8000/api/health/ > /tmp/codepulse-health.json 2>/dev/null; then
    BACKEND_OK=1
    break
  fi
  sleep 2
done
if [[ "$BACKEND_OK" != 1 ]]; then
  journalctl -u codepulse-backend -n 60 --no-pager || true
  die "Backend health check failed. Check: journalctl -u codepulse-backend -n 100 --no-pager"
fi
echo "Backend health: $(cat /tmp/codepulse-health.json)"
rm -f /tmp/codepulse-health.json

FRONTEND_OK=0
for _ in $(seq 1 20); do
  if curl -fsS --max-time 5 http://127.0.0.1:3000/ >/dev/null 2>&1; then
    FRONTEND_OK=1
    break
  fi
  sleep 2
done
if [[ "$FRONTEND_OK" != 1 ]]; then
  journalctl -u codepulse-frontend -n 60 --no-pager || true
  die "Frontend check failed. Check: journalctl -u codepulse-frontend -n 100 --no-pager"
fi

log "Checking the public HTTPS endpoint (ports 80 and 443 must also be open in the Oracle VCN Security List)"
PUBLIC_OK=0
for _ in $(seq 1 12); do
  if curl -fsS --max-time 10 "$ORIGIN/api/health/" >/dev/null 2>&1; then
    PUBLIC_OK=1
    break
  fi
  sleep 5
done
if [[ "$PUBLIC_OK" == 1 ]]; then
  echo "Public URL is reachable: $ORIGIN"
else
  echo "WARNING: The public check did not pass yet."
  echo "In Oracle Cloud, open ingress TCP ports 80 and 443 in the VCN Security List for this instance."
  echo "DNS for $SITE_HOST must also point to this VM. Recent Caddy logs:"
  journalctl -u caddy -n 30 --no-pager || true
fi

echo
echo "CODEPULSE is configured on this VM."
echo "Public URL: $ORIGIN"
echo "Admin panel: $ORIGIN/control-panel/"
echo "API health: $ORIGIN/api/health/"
