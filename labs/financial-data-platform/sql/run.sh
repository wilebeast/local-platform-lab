#!/usr/bin/env bash
# Creates and removes a private PostgreSQL cluster; requires local server binaries.
set -euo pipefail
script_dir="$(cd "$(dirname "$0")" && pwd)"
scratch="$(mktemp -d /tmp/data-publication.XXXXXX)"
cleanup() {
  if [[ -f "$scratch/db/postmaster.pid" ]]; then
    pg_ctl -D "$scratch/db" -m immediate -w stop >/dev/null
  fi
  rm -rf -- "$scratch"
}
trap cleanup EXIT
mkdir "$scratch/socket"
initdb -D "$scratch/db" -A trust >/dev/null
pg_ctl -D "$scratch/db" -l "$scratch/postgres.log" -w start \
  -o "-c listen_addresses='' -c unix_socket_directories='$scratch/socket'" >/dev/null
psql -X -h "$scratch/socket" -d postgres -v ON_ERROR_STOP=1 \
  -f "$script_dir/001_run_publication.sql" -f "$script_dir/002_capture_progress.sql" \
  -f "$script_dir/verify_publication.sql" -f "$script_dir/verify_capture.sql"

# Two independent sessions attempt to publish different Runs at the same generation.
psql_local=(psql -X -h "$scratch/socket" -d postgres -v ON_ERROR_STOP=1 -Atq)
for worker in red blue; do
  "${psql_local[@]}" -v worker="$worker" <<'SQL'
SELECT data_lab.register_run('withdrawal', 'race', :'worker', repeat('a', 64)) AS run_id \gset
SELECT data_lab.claim_run(:run_id, interval '1 minute') AS token \gset
SELECT data_lab.validate_run(:run_id, :token, :'worker', repeat('b', 64));
SQL
done
attempt_publication() {
  "${psql_local[@]}" -v worker="$1" <<'SQL'
SELECT coalesce(
    data_lab.publish_run(run_id, fence, 0)::text, 'rejected')
FROM data_lab.data_run
WHERE dataset = 'withdrawal' AND scope_key = 'race' AND run_key = :'worker';
SQL
}
attempt_publication red >"$scratch/red" &
red_pid=$!
attempt_publication blue >"$scratch/blue" &
blue_pid=$!
wait "$red_pid"
wait "$blue_pid"
observed="$(sort "$scratch/red" "$scratch/blue")"
if [[ "$observed" != $'1\nrejected' ]]; then
  printf 'Unexpected publication results: %s\n' "$observed" >&2
  exit 1
fi
printf 'Two-session publication check: one generation accepted, one rejected\n'
