#!/usr/bin/env python3
"""Optional DDL verification in a fresh, temporary PostgreSQL cluster.

Requires initdb, pg_ctl and psql in PATH. No existing database is contacted.
The server listens on a private Unix socket only and is stopped on exit.
This checks DDL and selected constraints, not service-level transaction protocols.
"""

from pathlib import Path
import os
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent


def main():
    binaries = {name: shutil.which(name) for name in ("initdb", "pg_ctl", "psql")}
    if not all(binaries.values()):
        raise SystemExit("Optional check requires initdb, pg_ctl and psql in PATH")
    with tempfile.TemporaryDirectory(prefix="recon-design-pg-", dir="/tmp") as temp:
        base = Path(temp)
        data, socket = base / "data", base / "socket"
        socket.mkdir(mode=0o700)
        # Remove inherited client connection settings. Explicit socket/database
        # flags below always target this temporary cluster.
        env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
        env["LC_ALL"] = "C"

        def command(argv, **kwargs):
            return subprocess.run(argv, env=env, text=True, capture_output=True, **kwargs)

        def must(argv):
            result = command(argv)
            if result.returncode:
                raise RuntimeError(result.stderr or result.stdout)

        must([binaries["initdb"], "-D", str(data), "-A", "trust", "--no-locale", "-E", "UTF8"])
        options = f"-c listen_addresses='' -c unix_socket_directories={socket} -p 15439 -c shared_buffers=16MB -c max_connections=10"
        started = False
        try:
            must([binaries["pg_ctl"], "-D", str(data), "-l", str(base / "server.log"), "-o", options, "-w", "start"])
            started = True

            def sql(body):
                return command([binaries["psql"], "-X", "-v", "ON_ERROR_STOP=1", "-h", str(socket),
                                "-p", "15439", "-d", "postgres", "-Atq"], input=body)

            def accept(name, body):
                result = sql(body)
                if result.returncode:
                    raise AssertionError(f"{name}: {result.stderr}")
                print(f"PASS {name}")

            def reject(name, body, expected):
                result = sql(body)
                if result.returncode == 0 or expected not in result.stderr:
                    raise AssertionError(f"{name}: expected rejection containing {expected!r}, got {result.stderr!r}")
                print(f"PASS {name}")

            accept("DDL creates tables, indexes and triggers", (ROOT / "schema-design.sql").read_text())
            accept("building snapshot accepts normalized facts", """
                INSERT INTO recon_contract_versions (contract_key,version,content_digest)
                    VALUES ('collect_vs_payment',1,repeat('a',64));
                INSERT INTO recon_snapshots (snapshot_id,source_key,parser_version)
                    VALUES ('SN-LOCAL-1','local_payment','v1');
                INSERT INTO recon_payment_facts VALUES
                    ('SN-LOCAL-1','account-1/collect/P1','row-1',10000,'CNY','succeeded','merchant-1','evidence/P1');
            """)
            reject("duplicate snapshot match key rejected", """
                INSERT INTO recon_payment_facts VALUES
                    ('SN-LOCAL-1','account-1/collect/P1','row-2',10000,'CNY','succeeded','merchant-1','evidence/P1');
            """, "duplicate key")
            reject("ready requires evidence metadata", "UPDATE recon_snapshots SET status='ready';", "check constraint")
            accept("ready transition with evidence metadata", """
                UPDATE recon_snapshots SET status='ready', raw_manifest_ref='raw/manifest-1',
                    facts_ref='facts/SN-LOCAL-1', facts_digest=repeat('b',64), record_count=1,
                    observed_through='2026-12-06T00:00:00Z' WHERE snapshot_id='SN-LOCAL-1';
            """)
            reject("ready snapshot immutable", "UPDATE recon_snapshots SET record_count=2;", "ready snapshot is immutable")
            reject("cannot append facts after ready", """
                INSERT INTO recon_payment_facts VALUES
                    ('SN-LOCAL-1','account-1/collect/P2','row-2',20000,'CNY','succeeded','merchant-1','evidence/P2');
            """, "only be appended while snapshot is building")
            reject("normalized evidence immutable", "UPDATE recon_payment_facts SET amount_minor=1;", "immutable reconciliation record")
            reject("published contract immutable", "UPDATE recon_contract_versions SET definition='{}';", "immutable reconciliation record")
            print("Verified only temporary DDL and listed constraints; no lease, repair or production migration claim.")
        finally:
            if started:
                must([binaries["pg_ctl"], "-D", str(data), "-m", "fast", "-w", "stop"])


if __name__ == "__main__":
    main()
