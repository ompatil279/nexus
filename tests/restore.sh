#!/usr/bin/env bash
# Run only with a dedicated local PostgreSQL cluster. No existing database is replaced.
set -euo pipefail
: "${DATABASE_URL:?Load local .env first}"
: "${REDIS_URL:?Load local .env first}"
work=$(mktemp -d)
src="nexus_check_${RANDOM}_$$"
dst="${src}_copy"
client=()
if [[ ${USE_COMPOSE:-0} == 1 ]]; then
  client=(docker compose exec -T -e PGUSER=nexus postgres)
fi
function run_pg() { "${client[@]}" "$@"; }
function clean_checks() {
  if [[ -f "$work/created_dst" ]]; then run_pg dropdb "$dst"; fi
  if [[ -f "$work/created_src" ]]; then run_pg dropdb "$src"; fi
  rm -rf -- "$work"
}
trap clean_checks EXIT
run_pg createdb "$src"
touch "$work/created_src"
run_pg createdb "$dst"
touch "$work/created_dst"
function upgrade() {
  (cd services/api && DATABASE_URL="${DATABASE_URL%/*}/$1" .venv/bin/python -m nexus.migrate)
}
function counts() {
  run_pg psql -XAtq -v ON_ERROR_STOP=1 -d "$1" <<'SQL'
SELECT format('SELECT %L,count(*) FROM %I',tablename,tablename) FROM pg_tables WHERE schemaname='public' ORDER BY tablename
\gexec
SQL
}
upgrade "$dst"
# A new database for the restore, after checking a clean install.
counts "$dst" >"$work/empty"
run_pg dropdb "$dst"
rm "$work/created_dst"
run_pg createdb "$dst"
touch "$work/created_dst"
for file in database/migrations/00[12]_*.sql; do
  run_pg psql -Xq -v ON_ERROR_STOP=1 -d "$src" <"$file"
done
run_pg psql -Xq -v ON_ERROR_STOP=1 -d "$src" <<'SQL'
CREATE TABLE schema_history(name text PRIMARY KEY, checksum text NOT NULL);
INSERT INTO users(email,password_hash) VALUES ('fixture@example.org','fixture-no-login');
SQL
for file in database/migrations/00[12]_*.sql; do
  printf "INSERT INTO schema_history VALUES ('%s','%s');\n" "$(basename "$file")" "$(sha256sum "$file" | cut -d' ' -f1)" | run_pg psql -Xq -v ON_ERROR_STOP=1 -d "$src"
done
upgrade "$src"
upgrade "$src"
run_pg psql -Xq -v ON_ERROR_STOP=1 -d "$src" <database/fixtures/sample.sql
run_pg psql -Xq -v ON_ERROR_STOP=1 -d "$src" <tests/schema.sql
counts "$src" >"$work/before"
grep -Fx 'users|1' "$work/before"
grep -Fx 'tasks|2' "$work/before"
run_pg pg_dump --no-owner --no-acl -Fc -d "$src" >"$work/snapshot"
run_pg pg_restore --no-owner --no-acl --exit-on-error --single-transaction -d "$dst" <"$work/snapshot"
counts "$dst" >"$work/after"
diff -u "$work/before" "$work/after"
diff -u <(cut -d'|' -f1 "$work/empty") <(cut -d'|' -f1 "$work/after")
cat "$work/after"
