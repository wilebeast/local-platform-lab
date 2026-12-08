#!/usr/bin/env python3
"""Run article experiments in a disposable PostgreSQL instance using a private Unix socket."""

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parent


def executable(name):
    found = shutil.which(name)
    if not found:
        raise RuntimeError(f"Install PostgreSQL client/server tools; missing: {name}")
    return found


class Database:
    def __init__(self, socket):
        self.env = os.environ.copy()
        # Ignore inherited connection settings: never use an existing business database.
        for key in list(self.env):
            if key.startswith("PG"):
                del self.env[key]
        self.env.update(PGHOST=str(socket), PGPORT="5432", PGUSER="lab_user", PGDATABASE="postgres")
        self.command = [executable("psql"), "-X", "-qAt", "-v", "ON_ERROR_STOP=1"]

    def run(self, sql, error=None):
        result = subprocess.run(self.command, input=sql, env=self.env, text=True, capture_output=True, timeout=25)
        if error is not None:
            assert result.returncode != 0 and error in result.stderr, (error, result.stdout, result.stderr)
            return result.stderr
        if result.returncode:
            raise RuntimeError(result.stderr)
        return result.stdout.strip()

    def reset(self):
        self.run("TRUNCATE allocation_reversal, receipt_allocation, receivable, payin_receipt;")

    def seed(self, receipt=10000, target=10000):
        self.reset()
        self.run(f"""
          INSERT INTO payin_receipt VALUES ('R','demo_owner','CNY',{receipt},0);
          INSERT INTO receivable VALUES ('A','demo_owner','CNY',{target},0),('B','demo_owner','CNY',{target},0);
        """)

    def apply(self, id, key, receipt, target, amount, error=None):
        # Identifiers here are fixed test literals; this is not a public SQL API.
        return self.run(f"SELECT allocate_receipt('{id}','demo_owner','{key}','{receipt}','{target}','CNY',{amount});", error)

    def reconcile(self):
        rows = self.run("""
          SELECT count(*) FROM payin_receipt r
          WHERE allocated_minor <> COALESCE((SELECT sum(amount_minor-reversed_minor)
            FROM receipt_allocation a WHERE a.receipt_id=r.id),0);
          SELECT count(*) FROM receivable r
          WHERE allocated_minor <> COALESCE((SELECT sum(amount_minor-reversed_minor)
            FROM receipt_allocation a WHERE a.receivable_id=r.id),0);
          SELECT count(*) FROM receipt_allocation a
          WHERE reversed_minor <> COALESCE((SELECT sum(amount_minor)
            FROM allocation_reversal v WHERE v.allocation_id=a.id),0);
        """)
        assert rows == "0\n0\n0", rows


@contextmanager
def private_database():
    initdb, pg_ctl = executable("initdb"), executable("pg_ctl")
    with tempfile.TemporaryDirectory(prefix="mn-article-") as location:
        temporary = Path(location)
        data, socket = temporary / "data", temporary / "socket"
        socket.mkdir(mode=0o700)
        environment = os.environ.copy()
        environment["LC_ALL"] = "C"
        initialized = subprocess.run([initdb,"-D",str(data),"-U","lab_user","--auth=trust","--no-locale","--encoding=UTF8"], env=environment, capture_output=True, text=True, timeout=60)
        if initialized.returncode:
            raise RuntimeError(initialized.stderr)
        options = f"-F -k '{socket}' -c listen_addresses='' -c max_connections=12 -c shared_buffers=16MB"
        started = False
        try:
            subprocess.run([pg_ctl,"-D",str(data),"-l",str(temporary/"server.log"),"-o",options,"-w","start"], env=environment, check=True, capture_output=True, text=True, timeout=30)
            started = True
            yield Database(socket)
        finally:
            if started:
                subprocess.run([pg_ctl,"-D",str(data),"-m","fast","-w","stop"], env=environment, check=True, capture_output=True, timeout=30)


def experiments(db):
    results = []

    def passed(name, evidence):
        db.reconcile()
        results.append({"case": name, "result": "passed", "evidence": evidence})
        print(f"PASS {name}: {evidence}", flush=True)

    db.run((ROOT / "schema.sql").read_text())
    db.run("INSERT INTO payin_receipt VALUES ('R1','demo_owner','CNY',1800000,0),('R2','demo_owner','CNY',700000,0); INSERT INTO receivable VALUES ('A','demo_owner','CNY',1000000,0),('B','demo_owner','CNY',1500000,0);")
    db.apply("AL1","k1","R1","A",1000000)
    db.apply("AL2","k2","R1","B",800000)
    db.apply("AL3","k3","R2","B",700000)
    assert db.run("SELECT sum(allocated_minor) FROM receivable;") == "2500000"
    passed("01_matrix", "receipts = allocations = receivables = 2500000 minor units")

    assert db.apply("ignored_new_id","k1","R1","A",1000000) == "AL1"
    assert db.run("SELECT count(*) FROM receipt_allocation;") == "3"
    passed("02_idempotent_replay", "same key and payload return AL1; still three allocations")
    db.apply("AL4","k1","R1","A",999999,error="request key conflict")
    passed("03_key_conflict", "same key with different amount rejected")

    wrong = db.run("SELECT sum(r.confirmed_minor) FROM payin_receipt r JOIN receipt_allocation a ON a.receipt_id=r.id;")
    correct = db.run("SELECT sum(r.confirmed_minor) FROM payin_receipt r WHERE EXISTS (SELECT 1 FROM receipt_allocation a WHERE a.receipt_id=r.id);")
    assert (wrong, correct) == ("4300000", "2500000")
    assert db.run("SELECT sum(DISTINCT amount) FROM (VALUES (10000),(10000)) AS t(amount);") == "10000"
    passed("04_join_fanout", "bad JOIN SUM = 4300000; EXISTS SUM = 2500000; DISTINCT values loses a real receipt")

    db.seed()
    db.apply("X1","x1","R","A",3000)
    db.apply("X2","x2","R","A",2000)
    assert db.run("SELECT count(*) FROM receipt_allocation WHERE receipt_id='R' AND receivable_id='A';") == "2"
    passed("05_same_pair_new_facts", "same endpoints, two distinct allocation commands, net 5000")

    sql="SELECT reverse_allocation('V1','demo_owner','v1','X1','CNY',1000);"
    assert db.run(sql)=="V1" and db.run(sql)=="V1"
    assert db.run("SELECT allocated_minor FROM payin_receipt WHERE id='R';") == "4000"
    assert db.run("SELECT count(*) FROM receipt_allocation;") == "2"
    passed("06_reversal_and_replay", "original allocations retained; one reversal; net reduced to 4000")
    db.run("SELECT reverse_allocation('V2','demo_owner','v2','X1','CNY',2001);", error="reversal exceeds")
    passed("07_excess_reversal", "cannot reverse more than remaining original allocation")

    db.seed(receipt=10000,target=5000)
    db.apply("F1","f1","R","A",6000,error="insufficient receivable capacity")
    assert db.run("SELECT allocated_minor FROM payin_receipt WHERE id='R';") == "0"
    assert db.run("SELECT count(*) FROM receipt_allocation;") == "0"
    passed("08_transaction_rollback", "receivable limit failure rolls back receipt counter and allocation insert")

    db.run("INSERT INTO receivable VALUES ('other','other_owner','CNY',10000,0),('usd','demo_owner','USD',10000,0);")
    for target in ["other","usd"]:
        db.run(f"INSERT INTO receipt_allocation (id,owner_id,request_key,receipt_id,receivable_id,currency,amount_minor) VALUES ('bad_{target}','demo_owner','bad_{target}','R','{target}','CNY',1);", error="foreign key constraint")
    passed("09_composite_foreign_keys", "direct inserts crossing owner or currency rejected by database")

    db.seed()
    first = subprocess.Popen(db.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=db.env, text=True)
    second = None
    try:
        first.stdin.write("BEGIN; SELECT allocate_receipt('C1','demo_owner','c1','R','A','CNY',8000);\n")
        first.stdin.flush()
        assert first.stdout.readline().strip() == "C1"
        second = subprocess.Popen(db.command + ["-c","SELECT allocate_receipt('C2','demo_owner','c2','R','B','CNY',8000);"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=db.env, text=True)
        time.sleep(0.25)
        assert second.poll() is None, "second transaction should wait for the parent row lock"
        first.stdin.write("COMMIT;\n\\q\n")
        first.stdin.flush()
        first.communicate(timeout=10)
        assert first.returncode == 0
        _, error = second.communicate(timeout=10)
        assert second.returncode != 0 and "insufficient receipt capacity" in error, error
    finally:
        for child in [first, second]:
            if child is not None and child.poll() is None:
                child.kill()
                child.communicate(timeout=5)
    assert db.run("SELECT allocated_minor FROM payin_receipt WHERE id='R';") == "8000"
    assert db.run("SELECT count(*) FROM receipt_allocation;") == "1"
    passed("10_two_connections", "second writer waited, then rejected; 10000 capacity allocated only 8000")

    assert db.run("WITH x(request,transfer,amount) AS (VALUES ('W1','T1',9800),('W2','T1',200),('W2','T2',4700)) SELECT request||':'||sum(amount) FROM x GROUP BY request ORDER BY request;") == "W1:9800\nW2:4900"
    assert db.run("WITH x(request,transfer,amount) AS (VALUES ('W1','T1',9800),('W2','T1',200),('W2','T2',4700)) SELECT transfer||':'||sum(amount) FROM x GROUP BY transfer ORDER BY transfer;") == "T1:10000\nT2:4700"
    passed("11_payout_plan", "plan only: W1=9800,W2=4900; T1=10000,T2=4700; no bank call")

    assert db.run("WITH p(seq,account,side,amount) AS (VALUES (1,'cash','debit',10000),(2,'income','credit',3000),(3,'income','credit',7000)) SELECT sum(CASE WHEN side='debit' THEN amount ELSE -amount END)||':'||count(*) FILTER (WHERE account='income') FROM p;") == "0:2"
    passed("12_posting_identity", "balanced journal; same income account has two distinct sequence numbers")

    db.run("INSERT INTO account_demo VALUES ('A1','CNY'),('A2','CNY'); INSERT INTO current_balance_demo VALUES ('A1',0);")
    db.run("INSERT INTO current_balance_demo VALUES ('A1',1);",error="duplicate key value")
    db.run("INSERT INTO current_balance_demo VALUES ('missing',0);",error="foreign key constraint")
    assert db.run("SELECT count(*) FROM account_demo a WHERE NOT EXISTS (SELECT 1 FROM current_balance_demo b WHERE b.account_id=a.id);") == "1"
    passed("13_one_to_one_optional", "balance identity allows at most one per account; A2 still has none, so minimum existence needs an extra business check")

    db.run("INSERT INTO payment_order_demo VALUES ('O1'); INSERT INTO payment_demo VALUES ('P1','O1'),('P2','O1');")
    db.run("INSERT INTO payment_demo VALUES ('P3','missing');",error="foreign key constraint")
    assert db.run("SELECT count(*)||':'||count(DISTINCT payment_order_id) FROM payment_demo;") == "2:1"
    db.run("DELETE FROM payment_order_demo WHERE id='O1';",error="foreign key constraint")
    passed("14_one_to_many_and_inverse", "O1 has two payments; each refers to one order; the chosen delete policy retains referenced records")

    db.run("INSERT INTO current_balance_demo VALUES ('A2',0); INSERT INTO card_demo VALUES ('C1','CNY'),('C2','CNY'); INSERT INTO card_funding_binding VALUES ('B1','C1','A1','CNY','active');")
    db.run("INSERT INTO card_funding_binding VALUES ('B2','C1','A2','CNY','active');",error="duplicate key value")
    db.run("BEGIN; UPDATE card_funding_binding SET status='inactive' WHERE id='B1'; INSERT INTO card_funding_binding VALUES ('B2','C1','A2','CNY','active'),('B3','C2','A2','CNY','active'); COMMIT;")
    assert db.run("SELECT count(*) FROM card_funding_binding WHERE card_id='C1';") == "2"
    assert db.run("SELECT count(*) FROM card_funding_binding WHERE card_id='C1' AND status='active';") == "1"
    assert db.run("SELECT count(*) FROM card_funding_binding WHERE account_id='A2' AND status='active';") == "2"
    passed("15_current_and_history", "C1 has two historical bindings but one active; A2 can currently fund two cards")
    return results


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, help="Write a JSON evidence report to an explicitly chosen file")
    args=parser.parse_args()
    with private_database() as db:
        version=db.run("SHOW server_version;")
        print(f"Disposable PostgreSQL {version}; private Unix socket; no TCP listener", flush=True)
        results=experiments(db)
    if args.report:
        args.report.write_text(json.dumps({"postgres_version":version,"cases":results,"case_count":len(results)},ensure_ascii=False,indent=2)+"\n")
    print(f"PASS: {len(results)} experiment groups; temporary database stopped and removed")


if __name__ == "__main__":
    main()
