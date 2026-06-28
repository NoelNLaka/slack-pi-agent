#!/bin/sh
set -e
WORKSPACE="${WORKSPACE:-/workspace}"

# Pi provider config — bake the literal key in (pi doesn't interpolate $ENV in headless runs)
mkdir -p /root/.pi/agent
python3 - <<'PY'
import os
s = open("/app/models.json").read()
s = s.replace("$OPENMODEL_API_KEY", os.environ.get("OPENMODEL_API_KEY", ""))
open("/root/.pi/agent/models.json", "w").write(s)
print("models.json written with literal key:", bool(os.environ.get("OPENMODEL_API_KEY")))
PY

git config --global user.email "${GIT_EMAIL:-pi-agent@users.noreply.github.com}"
git config --global user.name "${GIT_USER:-Pi Agent}"
git config --global http.sslVerify false

if [ ! -d "$WORKSPACE/.git" ]; then
  echo "Cloning ${GITHUB_REPO} into ${WORKSPACE}"
  git clone "https://${GIT_USER}:${GITHUB_TOKEN}@github.com/${GITHUB_REPO}.git" "$WORKSPACE"
else
  git -C "$WORKSPACE" pull || true
fi

cd /app
exec python3 slack_app.py
