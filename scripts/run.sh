#!/usr/bin/env bash
# One refresh, or (WATCH_UNTIL=HH:MM, ET) a refresh every 15 minutes until that time. Each refresh is committed and pushed.
set -uo pipefail
git config user.name "feed-bot"; git config user.email "feed-bot@users.noreply.github.com"
start=$(date +%s)
refresh() {
  python scripts/fetch.py || return 1
  git add data
  git diff --cached --quiet && return 0
  git commit -q -m "feed $(date -u +%FT%TZ)"
  for n in 1 2 3 4; do
    git push -q origin "HEAD:${GITHUB_REF_NAME:-main}" && return 0
    sleep $((n * 3))
    git fetch -q origin "${GITHUB_REF_NAME:-main}" && git rebase -q -X theirs FETCH_HEAD || git rebase --abort
  done
  echo "push failed"; return 1
}
now_et() { TZ=America/New_York date +%H%M; }
refresh; ok=$?
[[ "${WATCH_UNTIL:-}" =~ ^([01][0-9]|2[0-3]):[0-5][0-9]$ ]] || exit $ok
stop=${WATCH_UNTIL/:/}
while (( 10#$(now_et) < 10#$stop )); do
  if (( $(date +%s) - start > 19800 )); then          # 5.5 h: a job may not pass 6 h, so hand over to a new run
    gh workflow run feed.yml --ref "${GITHUB_REF_NAME:-main}" -f watch_until="$WATCH_UNTIL"; exit 0
  fi
  m=$(date +%M); s=$(date +%S)                          # reports post on the quarter hour; check 3 minutes after
  wait_s=$(( (15 - (10#$m + 12) % 15) * 60 - 10#$s )); (( wait_s < 60 )) && wait_s=$((wait_s + 900))
  sleep "$wait_s"; refresh || echo "refresh failed, trying again next time"
done
