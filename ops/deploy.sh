#!/usr/bin/env bash
# Runs on the server. The four projects are cloned side by side in ~/checker.
set -euo pipefail
commit=${1:?give the commit to deploy}
[[ $commit =~ ^[0-9a-f]{40}$ ]] || { echo "that is not a commit"; exit 1; }
cd "$(dirname "$0")/../.."

for project in chatbot-safety-eval grounded-qa llm-job-server; do
  git -C "$project" pull --ff-only
done
git -C ai-safety-checker fetch origin
git -C ai-safety-checker checkout --detach "$commit"

cd ai-safety-checker/ops
docker compose up -d --build --remove-orphans
for _ in $(seq 60); do
  if docker compose exec -T web python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8080/healthz')" 2>/dev/null; then
    echo "The site is up."
    exit 0
  fi
  sleep 2
done
docker compose logs --tail 50 web worker
echo "The site did not come up."
exit 1
