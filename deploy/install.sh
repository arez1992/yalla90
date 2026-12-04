#!/usr/bin/env bash
# One-time setup on an Oracle Cloud "Always Free" Ubuntu VM (ARM Ampere or x86).
# Run from the cloned repo:  bash deploy/install.sh
set -euo pipefail
cd "$(dirname "$0")/.."
APP_DIR="$(pwd)"
USER_NAME="$(whoami)"

echo "==> System packages"
sudo apt-get update -y
sudo apt-get install -y curl git build-essential debian-keyring debian-archive-keyring apt-transport-https

echo "==> Node.js 22"
if ! command -v node >/dev/null || [ "$(node -p 'process.versions.node.split(".")[0]')" -lt 22 ]; then
  curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
  sudo apt-get install -y nodejs
fi

echo "==> App dependencies + Chromium"
npm ci || npm install
sudo npx playwright-core install-deps chromium
npx playwright-core install chromium

echo "==> HTTPS with Caddy (free certificate on <ip>.sslip.io)"
if ! command -v caddy >/dev/null; then
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | sudo gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' | sudo tee /etc/apt/sources.list.d/caddy-stable.list
  sudo apt-get update -y && sudo apt-get install -y caddy
fi
IP="$(curl -fsS https://api.ipify.org)"
HOST="${IP//./-}.sslip.io"
echo "$HOST {
  reverse_proxy 127.0.0.1:8080
}" | sudo tee /etc/caddy/Caddyfile >/dev/null
sudo systemctl restart caddy

echo "==> Open ports 80/443 in the VM firewall (Oracle Ubuntu images block them by default)"
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT || true
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT || true
sudo netfilter-persistent save 2>/dev/null || true

echo "==> .env"
if [ ! -f .env ]; then
  cp .env.example .env
  sed -i "s|^PUBLIC_URL=.*|PUBLIC_URL=https://$HOST|" .env
  sed -i "s|^ADMIN_PASSWORD=.*|ADMIN_PASSWORD=$(openssl rand -hex 12)|" .env
  chmod 600 .env
fi

echo "==> systemd service"
sudo tee /etc/systemd/system/yalla90.service >/dev/null <<UNIT
[Unit]
Description=Yalla 90 auto-posting
After=network-online.target

[Service]
User=$USER_NAME
WorkingDirectory=$APP_DIR
ExecStart=/usr/bin/npm start
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload
sudo systemctl enable yalla90

echo
echo "Done. Next:"
echo "  1. nano .env      (fill in the keys)"
echo "  2. sudo systemctl restart yalla90"
echo "  3. Dashboard: https://$HOST   (password: grep ADMIN_PASSWORD .env)"
