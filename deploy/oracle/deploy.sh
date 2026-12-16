#!/usr/bin/env bash
# Deploy or update CODEPULSE on an Oracle Cloud Ubuntu VM.
# Run this from the repository root with Git Bash, WSL, macOS, or Linux.
set -Eeuo pipefail

usage() {
  cat <<'EOF'
Usage:
  bash deploy/oracle/deploy.sh <VM_IP> <SSH_USER> [PUBLIC_HOST]

Examples:
  bash deploy/oracle/deploy.sh 123.45.67.89 ubuntu
    -> https://123.45.67.89.sslip.io (HTTPS without buying a domain)

  bash deploy/oracle/deploy.sh 123.45.67.89 ubuntu codepulse.example.com
    -> https://codepulse.example.com (point the domain A record to VM_IP first)

Environment overrides:
  SSH_KEY       SSH private key path (default: ~/.ssh/codepulse_oracle)
  SECRETS_FILE  Deployment secrets file (default: deploy/oracle/secrets.env)
EOF
}

die() { echo "ERROR: $*" >&2; exit 1; }

[[ $# -ge 2 && $# -le 3 ]] || { usage; exit 1; }
VM_IP="$1"
VM_USER="$2"
SITE_HOST="${3:-${VM_IP}.sslip.io}"

[[ "$VM_IP" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]] || die "VM_IP must be an IPv4 address, for example 123.45.67.89"
[[ "$VM_USER" =~ ^[a-z_][a-z0-9_-]*$ ]] || die "SSH_USER has unexpected characters"
[[ "$SITE_HOST" =~ ^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$ ]] || die "PUBLIC_HOST must be a hostname without a path or port"
[[ "$SITE_HOST" != *..* ]] || die "PUBLIC_HOST must not contain '..'"

ORIGIN="https://$SITE_HOST"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SSH_KEY="${SSH_KEY:-$HOME/.ssh/codepulse_oracle}"
SECRETS_FILE="${SECRETS_FILE:-$REPO_ROOT/deploy/oracle/secrets.env}"
REMOTE_DIR="/tmp/codepulse-deploy"
TARGET="$VM_USER@$VM_IP"

[[ -f "$SSH_KEY" ]] || die "SSH key not found: $SSH_KEY. Create it or set SSH_KEY."
[[ -f "$SECRETS_FILE" ]] || die "Secrets file not found: $SECRETS_FILE"
grep -qE '^[[:space:]]*RESEND_API_KEY=.+' "$SECRETS_FILE" || die "RESEND_API_KEY is missing in $SECRETS_FILE"
for tool in ssh scp tar; do
  command -v "$tool" >/dev/null 2>&1 || die "Required tool is missing: $tool"
done

SSH_OPTS=(
  -i "$SSH_KEY"
  -o StrictHostKeyChecking=accept-new
  -o ServerAliveInterval=30
  -o ConnectTimeout=20
)

echo "Testing SSH connection to $TARGET..."
ssh "${SSH_OPTS[@]}" "$TARGET" "echo connected" >/dev/null || die "Cannot connect over SSH. Check VM_IP, SSH_USER, the SSH key, and port 22 in the Oracle Security List."

echo "Uploading application files..."
tar -C "$REPO_ROOT" -czf - \
  --exclude='.git' \
  --exclude='.venv' \
  --exclude='venv' \
  --exclude='node_modules' \
  --exclude='.next' \
  --exclude='backend/.env' \
  --exclude='backend/.env.local' \
  --exclude='backend/media' \
  --exclude='backend/staticfiles' \
  --exclude='frontend/.env.local' \
  --exclude='frontend/tsconfig.tsbuildinfo' \
  --exclude='deploy/oracle/secrets.env' \
  . | ssh "${SSH_OPTS[@]}" "$TARGET" "rm -rf '$REMOTE_DIR' && mkdir -p '$REMOTE_DIR/app' && tar -xzf - -C '$REMOTE_DIR/app'"

scp "${SSH_OPTS[@]}" "$SECRETS_FILE" "$TARGET:$REMOTE_DIR/secrets.env"
ssh "${SSH_OPTS[@]}" "$TARGET" "chmod 600 '$REMOTE_DIR/secrets.env'"

echo "Starting provisioning on the VM. This can take several minutes on the first run..."
set +e
ssh "${SSH_OPTS[@]}" "$TARGET" "sudo bash '$REMOTE_DIR/app/deploy/oracle/provision.sh' --origin '$ORIGIN' --host '$SITE_HOST' --app-dir '$REMOTE_DIR/app' --secrets-file '$REMOTE_DIR/secrets.env'"
STATUS=$?
set -e

ssh "${SSH_OPTS[@]}" "$TARGET" "rm -rf '$REMOTE_DIR'" >/dev/null 2>&1 || true

if [[ "$STATUS" -ne 0 ]]; then
  die "Remote provisioning failed (exit $STATUS). Read the message above, then check the service logs on the VM."
fi

echo
echo "Deploy finished: $ORIGIN"
if command -v curl >/dev/null 2>&1; then
  echo "Checking the public health endpoint..."
  if curl -fsS --max-time 20 "$ORIGIN/api/health/"; then
    echo
  else
    echo "Public health check failed from this computer."
    echo "Open ingress TCP ports 80 and 443 in the Oracle VCN Security List for this instance."
    echo "For a custom domain, make sure its A record points to $VM_IP."
    echo "Then run: bash deploy/oracle/deploy.sh $VM_IP $VM_USER $SITE_HOST"
  fi
fi
