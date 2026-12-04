#!/usr/bin/env bash
# Pull the latest code and restart.
set -euo pipefail
cd "$(dirname "$0")/.."
git pull --ff-only
npm ci || npm install
sudo systemctl restart yalla90
echo "Updated."
