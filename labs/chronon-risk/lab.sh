#!/usr/bin/env bash
set -euo pipefail
LAB_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
SERVICE_DIR="$(CDPATH= cd -- "$LAB_DIR/../../app/risk-control-service" && pwd)"
CONTEXT=colima-chronon-coach
CONTAINER=chronon-coach-main-1
JAR=/srv/onlineImpl/target/scala-2.12/mongo-online-impl-assembly-0.1.0-SNAPSHOT.jar
CLASSPATH="/srv/coach-fetch:/srv/spark/spark_embedded.jar:$JAR"
DOCKER=(docker --context "$CONTEXT")
mkdir -p "$LAB_DIR/.runtime" "$LAB_DIR/evidence"
cd "$LAB_DIR"

compose() {
  if docker compose version >/dev/null 2>&1; then
    "${DOCKER[@]}" compose -f "$LAB_DIR/compose.yaml" "$@"
  elif [[ -x "$LAB_DIR/.runtime/docker-compose" ]]; then
    "$LAB_DIR/.runtime/docker-compose" --context "$CONTEXT" -f "$LAB_DIR/compose.yaml" "$@"
  else
    printf '%s\n' 'Docker Compose is required; see README.md setup instructions.' >&2
    exit 1
  fi
}
inside() { "${DOCKER[@]}" exec "$CONTAINER" bash -c "$1"; }
initialize() {
  inside "python3 /lab/scripts/prepare.py && mkdir -p /srv/coach-fetch && scalac -cp /srv/spark/spark_embedded.jar:$JAR -d /srv/coach-fetch /lab/scripts/CoachFetch.scala"
}
evaluate() {
  (
    cd "$SERVICE_DIR"
    GOPATH="${GOPATH:-/tmp/local-platform-gopath}" \
    GOMODCACHE="${GOMODCACHE:-/tmp/chronon-coach-go-mod}" \
    GOCACHE="${GOCACHE:-/tmp/local-platform-go-cache}" \
      go run ./cmd/risk-chronon-coach --rule-file "$LAB_DIR/rapid_outflow.cel" "$@"
  )
}

case "${1:-help}" in
  up)
    compose up -d
    initialize
    ;;
  compute)
    variant="${2:-baseline}"
    case "$variant" in
      baseline) data=/lab/data/coach_movements.csv ;;
      low) data=/lab/data/coach_movements_low.csv ;;
      *) printf '%s\n' 'variant must be baseline or low' >&2; exit 1 ;;
    esac
    # Prevent concurrent local recomputations from changing the same demo KV.
    if ! mkdir "$LAB_DIR/.runtime/compute.lock" 2>/dev/null; then
      printf '%s\n' 'Another coach computation is running; inspect before removing a stale .runtime/compute.lock.' >&2
      exit 1
    fi
    trap 'rmdir "$LAB_DIR/.runtime/compute.lock"' EXIT
    rm -f evidence/materialization.json
    printf '%s\n' "Loading synthetic transactions ($variant)..."
    "${DOCKER[@]}" exec -e COACH_MOVEMENTS_CSV="$data" "$CONTAINER" bash -c \
      'spark-shell --master "local[2]" --driver-memory 1g -i /lab/scripts/load-data.scala' > evidence/01-load-data.log 2>&1
    initialize > evidence/00-prepare.log 2>&1
    printf '%s\n' 'Compiling and backfilling Chronon TEMPORAL definitions...'
    inside 'compile.py --conf joins/coach/withdrawal.py --force-overwrite && compile.py --conf group_bys/coach/fund_activity.py --force-overwrite && spark-sql -e "DROP TABLE IF EXISTS default.coach_withdrawal_v1; DROP TABLE IF EXISTS default.coach_withdrawal_v1_left; DROP TABLE IF EXISTS default.coach_withdrawal_v1_coach_fund_activity_v1; DROP TABLE IF EXISTS default.coach_fund_activity_v1_upload;" && run.py --conf production/joins/coach/withdrawal.v1 --ds 2026-11-29 --start-ds 2026-11-28' > evidence/02-backfill.log 2>&1
    "${DOCKER[@]}" exec -e COACH_VARIANT="$variant" "$CONTAINER" bash -c \
      'spark-shell --master "local[2]" --driver-memory 1g -i /lab/scripts/verify-backfill.scala' > evidence/03-verify-backfill.log 2>&1
    grep -q COACH_BACKFILL_VERIFIED evidence/03-verify-backfill.log
    printf '%s\n' 'Uploading Chronon aggregation state into MongoDB...'
    inside "run.py --mode upload --conf production/group_bys/coach/fund_activity.v1 --ds 2026-11-28 && spark-submit --master 'local[2]' --driver-memory 1g --class ai.chronon.quickstart.online.Spark2MongoLoader '$JAR' default.coach_fund_activity_v1_upload 'mongodb://coach:coach-local-only@mongodb:27017/?authSource=admin'" > evidence/04-upload.log 2>&1
    inside "/usr/local/openjdk-8/bin/java -Xmx256m -cp '$CLASSPATH' CoachFetch org-chronon-coach 1795910400000" > evidence/05-native-fetch.log 2>&1
    expected=95000
    if [[ "$variant" == low ]]; then expected=50000; fi
    python3 - "$expected" <<'PY'
import json,sys
from pathlib import Path
lines=Path('evidence/05-native-fetch.log').read_text().splitlines()
values=[json.loads(x.split('=',1)[1]) for x in lines if x.startswith('COACH_FEATURE_JSON=')]
assert values==[{'inflow_amt_sum_1d':100000,'outflow_amt_sum_1d':int(sys.argv[1])}], values
print('Native Chronon Fetcher verified:', values[0])
PY
    python3 scripts/materialization.py "$variant" > evidence/materialization-summary.log
    cp evidence/backfill.json "evidence/backfill-$variant.json"
    printf '%s\n' "Materialization ready ($variant). Run ./lab.sh serve, then ./lab.sh evaluate."
    ;;
  serve)
    if curl -fsS --max-time 3 http://127.0.0.1:18087/health >/dev/null 2>&1; then
      printf '%s\n' 'Teaching bridge is already ready.'
    else
      if inside 'pgrep -f "^python3 -u /lab/scripts/bridge.py$" >/dev/null'; then
        printf '%s\n' 'Bridge process exists; inspect evidence/materialization.json and bridge.log.'
      else
        "${DOCKER[@]}" exec -d "$CONTAINER" bash -c 'exec python3 -u /lab/scripts/bridge.py > /evidence/bridge.log 2>&1'
      fi
    fi
    ;;
  evaluate) shift; evaluate "$@" ;;
  source)
    inside "spark-sql --hiveconf hive.cli.print.header=true -e \"SELECT event_id, subject_id, currency, inflow_amt, outflow_amt, ts, from_unixtime(CAST(ts / 1000 AS BIGINT), 'yyyy-MM-dd HH:mm:ss') AS event_time_utc, ds FROM data.coach_movements ORDER BY ts; SELECT request_id, subject_id, currency, ts, from_unixtime(CAST(ts / 1000 AS BIGINT), 'yyyy-MM-dd HH:mm:ss') AS as_of_utc, ds FROM data.coach_withdrawals ORDER BY ts;\""
    ;;
  backfill)
    inside "spark-sql --hiveconf hive.cli.print.header=true -e \"SELECT subject_id, currency, from_unixtime(CAST(ts / 1000 AS BIGINT), 'yyyy-MM-dd HH:mm:ss') AS as_of_utc, coach_fund_activity_v1_inflow_amt_sum_1d AS inflow_minor, coach_fund_activity_v1_outflow_amt_sum_1d AS outflow_minor FROM default.coach_withdrawal_v1 ORDER BY ts;\""
    ;;
  fetch)
    inside "/usr/local/openjdk-8/bin/java -Xmx256m -cp '$CLASSPATH' CoachFetch org-chronon-coach 1795910400000" | grep '^COACH_FEATURE_JSON='
    ;;
  mongo)
    "${DOCKER[@]}" exec chronon-coach-mongodb-1 mongosh --quiet --username coach --password coach-local-only --authenticationDatabase admin \
      --eval 'const d=db.getSiblingDB("chronon"); printjson(d.getCollectionNames().map(n=>({collection:n,documents:d.getCollection(n).countDocuments({})}))); const c=d.getCollection("COACH_FUND_ACTIVITY_V1_BATCH"); const x=c.findOne(); const types={}; for(const k in x){types[k]=(x[k] && x[k]._bsontype)||typeof x[k];} printjson({document_field_types:types}); printjson(c.findOne({}, {keyBytes:1,ts:1}));'
    ;;
  status)
    compose ps
    "${DOCKER[@]}" stats --no-stream --format '{{.Name}} CPU={{.CPUPerc}} MEM={{.MemUsage}}'
    ;;
  stop)
    compose stop
    colima stop chronon-coach
    ;;
  *)
    printf '%s\n' 'Usage: ./lab.sh up | compute [baseline|low] | serve | source | backfill | mongo | fetch | evaluate [flags] | status | stop'
    ;;
esac
