#!/usr/bin/env python3
"""Disposable PostgreSQL experiments plus one explicitly simulated provider example."""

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
        # Never inherit an existing database, service, URI, password, or host.
        for key in list(self.env):
            if key.startswith('PG'):
                del self.env[key]
        self.env.update(PGHOST=str(socket), PGPORT='5432', PGUSER='lab_user', PGDATABASE='postgres', LC_ALL='C')
        self.command = [executable('psql'), '-X', '-qAt', '-v', 'ON_ERROR_STOP=1']

    def run(self, sql, error=None):
        result = subprocess.run(self.command, input=sql, env=self.env, text=True, capture_output=True, timeout=20)
        if error is not None:
            assert result.returncode != 0 and error in result.stderr, (error, result.stdout, result.stderr)
            return result.stderr
        if result.returncode:
            raise RuntimeError(result.stderr)
        return result.stdout.strip()


@contextmanager
def private_database():
    initdb, pg_ctl = executable('initdb'), executable('pg_ctl')
    with tempfile.TemporaryDirectory(prefix='state-machine-article-') as location:
        temporary = Path(location)
        data, socket = temporary/'data', temporary/'socket'
        socket.mkdir(mode=0o700)
        environment = os.environ.copy()
        environment['LC_ALL'] = 'C'
        initialized = subprocess.run([initdb, '-D', str(data), '-U', 'lab_user', '--auth=trust', '--no-locale', '--encoding=UTF8'], env=environment, capture_output=True, text=True, timeout=60)
        if initialized.returncode:
            raise RuntimeError(initialized.stderr)
        options = f"-F -k '{socket}' -c listen_addresses='' -c max_connections=12 -c shared_buffers=16MB"
        started = False
        try:
            subprocess.run([pg_ctl, '-D', str(data), '-l', str(temporary/'server.log'), '-o', options, '-w', 'start'], env=environment, check=True, capture_output=True, text=True, timeout=30)
            started = True
            yield Database(socket)
        finally:
            if started:
                subprocess.run([pg_ctl, '-D', str(data), '-m', 'fast', '-w', 'stop'], env=environment, check=True, capture_output=True, timeout=30)


def experiments(db):
    results = []

    def passed(name, evidence, kind='database'):
        results.append(dict(case=name, result='passed', kind=kind, evidence=evidence))
        print(f'PASS {name}: {evidence}', flush=True)

    db.run((ROOT/'schema.sql').read_text())

    db.run("INSERT INTO instruction_unchecked VALUES ('T1','W1',8000,'created'),('T2','W1',8000,'created'); UPDATE instruction_unchecked SET status='processing'; UPDATE instruction_unchecked SET status='succeeded';")
    assert db.run("SELECT sum(amount_minor) FROM instruction_unchecked WHERE status='succeeded';") == '16000'
    passed('01_legal_states_excess_total', 'two legal per-instruction paths total 16000 against a scenario budget of 10000; no aggregate guard')

    db.run("INSERT INTO instruction_wrong VALUES ('T1','W1',8000,'succeeded'),('T2','W1',8000,'processing');")
    assert db.run('SELECT count(*) FROM instruction_wrong;') == '2'
    db.run("UPDATE instruction_wrong SET status='succeeded' WHERE id='T2';", error='duplicate key value')
    passed('02_wrong_composite_index', 'succeeded and processing coexist; only the later status update conflicts; no provider call made')

    db.run("INSERT INTO instruction_exclusive VALUES ('T1','W1',10000,'processing');")
    db.run("INSERT INTO instruction_exclusive VALUES ('T2','W1',10000,'created');", error='duplicate key value')
    db.run("UPDATE instruction_exclusive SET status='unknown' WHERE id='T1';")
    db.run("INSERT INTO instruction_exclusive VALUES ('T2','W1',10000,'created');", error='duplicate key value')
    db.run("UPDATE instruction_exclusive SET status='succeeded' WHERE id='T1';")
    db.run("INSERT INTO instruction_exclusive VALUES ('T2','W1',10000,'created');", error='duplicate key value')
    passed('03_one_non_failed_slot', 'processing, unknown and succeeded each retain the unique request slot')

    db.run("INSERT INTO instruction_exclusive VALUES ('F1','W2',10000,'processing'); UPDATE instruction_exclusive SET status='failed' WHERE id='F1'; INSERT INTO instruction_exclusive VALUES ('F2','W2',10000,'created');")
    assert db.run("SELECT count(*) FROM instruction_exclusive WHERE request_id='W2';") == '2'
    passed('04_failed_retry', 'one failed historical attempt and a new attempt coexist; failure evidence is assumed for this database-only fixture')

    db.run("INSERT INTO instruction_exclusive VALUES ('S1','SPLIT',6000,'succeeded');")
    db.run("INSERT INTO instruction_exclusive VALUES ('S2','SPLIT',4000,'created');", error='duplicate key value')
    passed('05_valid_split_blocked', 'unique non-failed slot also blocks a legitimate second 4000 after a first 6000 success')

    db.run("INSERT INTO instruction_active_only VALUES ('A1','W1',6000,'created'); UPDATE instruction_active_only SET status='processing' WHERE id='A1'; UPDATE instruction_active_only SET status='succeeded' WHERE id='A1'; INSERT INTO instruction_active_only VALUES ('A2','W1',6000,'created'); UPDATE instruction_active_only SET status='processing' WHERE id='A2'; UPDATE instruction_active_only SET status='succeeded' WHERE id='A2';")
    assert db.run("SELECT sum(amount_minor) FROM instruction_active_only WHERE status='succeeded';") == '12000'
    passed('06_serial_still_exceeds', 'only one active instruction at a time, yet sequential successes total 12000 against a scenario budget of 10000')

    db.run("INSERT INTO funding_account VALUES ('shared',10000,0); INSERT INTO instruction_exclusive VALUES ('X1','REQ1',8000,'succeeded'),('X2','REQ2',8000,'succeeded');")
    assert db.run("SELECT sum(amount_minor) FROM instruction_exclusive WHERE request_id IN ('REQ1','REQ2');") == '16000'
    passed('07_request_scope_not_account_scope', 'distinct requests each satisfy uniqueness, but their scenario total 16000 exceeds the shared 10000 account')

    db.run("INSERT INTO funding_account VALUES ('concurrent',10000,0);")
    reserve = "UPDATE funding_account SET reserved_minor=reserved_minor+8000 WHERE id='concurrent' AND reserved_minor<=balance_minor-8000 RETURNING reserved_minor;"
    first = subprocess.Popen(db.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=db.env, text=True)
    second = None
    try:
        first.stdin.write('BEGIN; '+reserve+'\n')
        first.stdin.flush()
        assert first.stdout.readline().strip() == '8000'
        second_env = dict(db.env, PGAPPNAME='state_lab_second')
        second = subprocess.Popen(db.command+['-c',reserve], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=second_env, text=True)
        observed_wait = False
        for _ in range(40):
            if db.run("SELECT count(*) FROM pg_stat_activity WHERE application_name='state_lab_second' AND wait_event_type='Lock';") == '1':
                observed_wait = True
                break
            time.sleep(0.05)
        assert observed_wait, 'must observe second real connection waiting on a database lock'
        first.stdin.write('COMMIT;\n\\q\n')
        first.stdin.flush()
        first.communicate(timeout=10)
        assert first.returncode == 0
        output, error = second.communicate(timeout=10)
        assert second.returncode == 0 and output.strip() == '', (output,error)
    finally:
        for process in [first,second]:
            if process is not None and process.poll() is None:
                process.kill()
                process.communicate(timeout=5)
    assert db.run("SELECT reserved_minor FROM funding_account WHERE id='concurrent';") == '8000'
    passed('08_real_concurrent_reservation', 'observed second connection waiting for a lock, then zero rows qualified; only 8000 reserved')

    db.run("INSERT INTO quota_request VALUES ('Q1',10000,0,8000); INSERT INTO completion_instruction VALUES ('C1','Q1',8000,'processing');")
    assert db.run("SELECT confirm_demo('C1');") == 'completed'
    assert db.run("SELECT confirm_demo('C1');") == 'replayed_or_conflict'
    assert db.run("SELECT completed_minor||':'||reserved_minor FROM quota_request WHERE id='Q1';") == '8000:0'
    passed('09_repeated_confirmation', 'completion replay does not add completed amount or release the reservation twice')

    db.run("INSERT INTO quota_request VALUES ('Q2',10000,0,0); INSERT INTO completion_instruction VALUES ('C2','Q2',8000,'processing');")
    db.run("SELECT confirm_demo('C2');", error='missing reservation')
    assert db.run("SELECT status FROM completion_instruction WHERE id='C2';") == 'processing'
    passed('10_completion_rollback', 'missing reservation rejects confirmation and rolls back the earlier status update')

    # Independent in-memory witness: explicitly a simulated provider, never a bank call.
    provider_payments = []
    db.run("INSERT INTO instruction_exclusive VALUES ('P1','TIMEOUT',10000,'processing');")
    provider_payments.append(dict(operation='P1',amount_minor=10000))
    # Deliberately incorrect application policy: timeout is labeled final failure.
    db.run("UPDATE instruction_exclusive SET status='failed' WHERE id='P1'; INSERT INTO instruction_exclusive VALUES ('P2','TIMEOUT',10000,'processing');")
    provider_payments.append(dict(operation='P2',amount_minor=10000))
    db.run("UPDATE instruction_exclusive SET status='succeeded' WHERE id='P2';")
    local_success = db.run("SELECT sum(amount_minor) FROM instruction_exclusive WHERE request_id='TIMEOUT' AND status='succeeded';")
    assert local_success == '10000' and sum(p['amount_minor'] for p in provider_payments) == 20000
    passed('11_false_failure_external_counterexample', 'simulated provider total 20000, local successful total 10000; unique index cannot repair a false failed classification', kind='database_and_simulated_provider')
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, help='Optional JSON evidence output')
    args = parser.parse_args()
    with private_database() as db:
        version = db.run('SELECT version();').split(' on ')[0]
        results = experiments(db)
    report = dict(database=version, case_count=len(results), database_cases=10, simulated_provider_cases=1, cases=results, boundaries='Disposable private PostgreSQL only; no Kind, existing databases, real provider calls or production ledger.')
    if args.report:
        args.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(f'PASS {len(results)} groups; disposable PostgreSQL stopped and removed',flush=True)


if __name__ == '__main__':
    main()
