#!/usr/bin/env python3
"""Disposable PostgreSQL experiments. No existing DB or Kind cluster is used."""
import argparse
import json
import os
from pathlib import Path
import selectors
import shutil
import subprocess
import tempfile
import time


class Session:
    def __init__(self, binary, env, name):
        self.p = subprocess.Popen(
            [str(binary), '-X', '-qAt', '-v', 'ON_ERROR_STOP=1'],
            env=dict(env, PGAPPNAME=name), stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0)
        self.buffer = b''

    def send(self, sql):
        self.p.stdin.write(sql.encode())
        self.p.stdin.flush()

    def until(self, marker):
        token = (marker + '\n').encode()
        deadline = time.monotonic() + 10
        with selectors.DefaultSelector() as selector:
            selector.register(self.p.stdout, selectors.EVENT_READ)
            while token not in self.buffer:
                if time.monotonic() >= deadline:
                    raise TimeoutError('session did not reach ' + marker)
                if not selector.select(0.1):
                    continue
                block = os.read(self.p.stdout.fileno(), 4096)
                if not block:
                    raise RuntimeError(self.buffer.decode())
                self.buffer += block
        result, self.buffer = self.buffer.split(token, 1)
        return result.decode().strip()

    def execute(self, statement, marker):
        self.send(statement + '\n\\echo ' + marker + '\n')
        return self.until(marker)

    def close(self):
        if self.p.poll() is None:
            try:
                self.send('ROLLBACK;\n\\q\n')
                self.p.wait(timeout=3)
            except (BrokenPipeError, subprocess.TimeoutExpired):
                self.p.kill()
                self.p.wait()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--bin-dir', default='/opt/homebrew/opt/postgresql@18/bin')
    parser.add_argument('--evidence', type=Path, default=Path(__file__).with_name('postgres-results.json'))
    args = parser.parse_args()
    binary = Path(args.bin_dir)
    for name in ('initdb', 'pg_ctl', 'psql'):
        if not (binary / name).is_file():
            raise SystemExit('Missing PostgreSQL binary: ' + str(binary / name))
    run = Path(tempfile.mkdtemp(prefix='payment-editorial-pg-'))
    data, sock = run / 'data', run / 'socket'
    sock.mkdir()
    env = dict(os.environ, PGHOST=str(sock), PGPORT='55439', PGUSER='coach',
               PGDATABASE='postgres', LC_ALL='C')
    # Prevent inherited connection credentials or libpq options from redirecting the lab.
    for key in ('PGSERVICE', 'PGSERVICEFILE', 'PGOPTIONS', 'PGPASSWORD', 'PGPASSFILE'):
        env.pop(key, None)
    evidence = {'kind': 'isolated local PostgreSQL experiment', 'real_provider_called': False}
    started, stopped = False, False

    def command(argv):
        return subprocess.run(argv, env=env, text=True, capture_output=True,
                              check=True, timeout=40)

    def sql(statement, expected_error=False):
        p = subprocess.run([str(binary / 'psql'), '-X', '-qAt', '-v', 'ON_ERROR_STOP=1',
                            '-c', statement], env=env, text=True, capture_output=True, timeout=15)
        if expected_error:
            assert p.returncode != 0, 'expected SQL transaction failure'
            assert 'division by zero' in p.stderr, p.stderr
        elif p.returncode:
            raise RuntimeError(p.stderr)
        return p.stdout.strip()

    try:
        command([str(binary / 'initdb'), '-D', str(data), '-U', 'coach', '-A', 'trust',
                 '--encoding=UTF8', '--no-locale'])
        command([str(binary / 'pg_ctl'), '-D', str(data), '-l', str(run / 'server.log'),
                 '-o', f"-k {sock} -p 55439 -c listen_addresses='' -c shared_buffers=16MB -c max_connections=10",
                 '-w', 'start'])
        started = True
        evidence['server_version'] = sql('SHOW server_version;')
        sql('CREATE TABLE funds(id text PRIMARY KEY, posted bigint NOT NULL, held bigint NOT NULL);'
            "INSERT INTO funds VALUES ('merchant',10000,0);")
        a, b = Session(binary / 'psql', env, 'editorial_a'), Session(binary / 'psql', env, 'editorial_b')
        try:
            read = "BEGIN ISOLATION LEVEL READ COMMITTED; SELECT posted-held FROM funds WHERE id='merchant';"
            assert a.execute(read, 'A_READ') == '10000'
            assert b.execute(read, 'B_READ') == '10000'
            update = "UPDATE funds SET held=held+8000 WHERE id='merchant'; COMMIT;"
            a.execute(update, 'A_BAD_COMMIT')
            b.execute(update, 'B_BAD_COMMIT')
            assert sql('SELECT held,posted-held FROM funds;') == '16000|-6000'
            evidence['unsafe_precheck'] = {'both_reads': 10000, 'held': 16000, 'available': -6000}

            sql('UPDATE funds SET held=0;')
            guarded = ("WITH changed AS (UPDATE funds SET held=held+8000 "
                       "WHERE id='merchant' AND posted-held>=8000 RETURNING id) SELECT count(*) FROM changed;")
            assert a.execute('BEGIN ISOLATION LEVEL READ COMMITTED; ' + guarded, 'A_SAFE_UPDATE') == '1'
            b.send('BEGIN ISOLATION LEVEL READ COMMITTED; ' + guarded + '\nCOMMIT;\n\\echo B_SAFE_COMMIT\n')
            deadline, blocked = time.monotonic() + 5, False
            while time.monotonic() < deadline:
                blocked = sql("SELECT EXISTS(SELECT 1 FROM pg_stat_activity WHERE application_name='editorial_b' AND wait_event_type='Lock');") == 't'
                if blocked:
                    break
                time.sleep(0.02)
            assert blocked, 'second connection did not demonstrate actual lock waiting'
            a.execute('COMMIT;', 'A_SAFE_COMMIT')
            assert b.until('B_SAFE_COMMIT') == '0'
            assert sql('SELECT held,posted-held FROM funds;') == '8000|2000'
            evidence['guarded_update'] = {'second_connection_waited_for_lock': True,
                                           'accepted': 1, 'rejected': 1, 'held': 8000, 'available': 2000}
            sql('UPDATE funds SET held=0;')
            sql("BEGIN; UPDATE funds SET held=8000; SELECT 1/0; COMMIT;", expected_error=True)
            assert sql('SELECT held FROM funds;') == '0'
            evidence['reservation_rollback'] = 'no partial hold remains'
        finally:
            a.close()
            b.close()

        sql('''
CREATE TABLE merchant_funds(id text PRIMARY KEY, posted bigint NOT NULL,
 refund_held bigint NOT NULL CHECK(refund_held>=0), payout_held bigint NOT NULL CHECK(payout_held>=0));
INSERT INTO merchant_funds VALUES ('merchant',10000,0,0);
CREATE TABLE refunds(id text PRIMARY KEY, amount bigint NOT NULL CHECK(amount>0), state text NOT NULL);
CREATE TABLE fund_operations(id text PRIMARY KEY, amount bigint NOT NULL);
CREATE FUNCTION reserve_refund(p_id text, p_amount bigint) RETURNS text LANGUAGE plpgsql AS $$
DECLARE prior refunds%ROWTYPE;
BEGIN
 PERFORM 1 FROM merchant_funds WHERE id='merchant' FOR UPDATE;
 SELECT * INTO prior FROM refunds WHERE id=p_id;
 IF FOUND THEN
   IF prior.amount<>p_amount THEN RAISE EXCEPTION 'idempotency conflict'; END IF;
   RETURN 'replayed';
 END IF;
 IF p_amount<=0 THEN RAISE EXCEPTION 'invalid amount'; END IF;
 UPDATE merchant_funds SET refund_held=refund_held+p_amount
 WHERE id='merchant' AND posted-refund_held-payout_held>=p_amount;
 IF NOT FOUND THEN RAISE EXCEPTION 'insufficient funds'; END IF;
 INSERT INTO refunds VALUES(p_id,p_amount,'processing');
 RETURN 'reserved';
END $$;
CREATE FUNCTION finish_refund(p_id text) RETURNS text LANGUAGE plpgsql AS $$
DECLARE r refunds%ROWTYPE;
BEGIN
 PERFORM 1 FROM merchant_funds WHERE id='merchant' FOR UPDATE;
 SELECT * INTO r FROM refunds WHERE id=p_id FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'missing refund'; END IF;
 IF r.state='succeeded' THEN RETURN 'replayed'; END IF;
 IF r.state<>'processing' THEN RAISE EXCEPTION 'invalid state'; END IF;
 UPDATE merchant_funds SET posted=posted-r.amount,refund_held=refund_held-r.amount
 WHERE id='merchant' AND refund_held>=r.amount;
 IF NOT FOUND THEN RAISE EXCEPTION 'missing funds permit'; END IF;
 INSERT INTO fund_operations VALUES('refund:'||p_id,r.amount);
 UPDATE refunds SET state='succeeded' WHERE id=p_id;
 RETURN 'applied';
END $$;
''')
        # Counterexample: external refund is simulated as confirmed, with no prior hold.
        approved = sql("WITH u AS(UPDATE merchant_funds SET payout_held=payout_held+8000 "
                       "WHERE id='merchant' AND posted-refund_held-payout_held>=8000 RETURNING id) SELECT count(*) FROM u;")
        assert approved == '1'
        evidence['refund_without_prior_permit'] = {'simulated_external_refund': 6000,
                                                   'approved_payout': 8000, 'total_claims': 14000, 'original': 10000}
        sql('UPDATE merchant_funds SET payout_held=0;')
        assert sql("SELECT reserve_refund('RF1',6000);") == 'reserved'
        assert sql("SELECT reserve_refund('RF1',6000);") == 'replayed'
        sql("BEGIN; SELECT finish_refund('RF1'); SELECT 1/0; COMMIT;", expected_error=True)
        assert sql("SELECT posted,refund_held,payout_held,posted-refund_held-payout_held FROM merchant_funds;") == '10000|6000|0|4000'
        assert sql('SELECT count(*) FROM fund_operations;') == '0'
        denied = sql("WITH u AS(UPDATE merchant_funds SET payout_held=payout_held+8000 "
                     "WHERE id='merchant' AND posted-refund_held-payout_held>=8000 RETURNING id) SELECT count(*) FROM u;")
        assert denied == '0'
        evidence['refund_commit_failure'] = {'posted': 10000, 'refund_held': 6000,
                                              'available': 4000, 'payout_8000_rejected': True}
        assert sql("WITH u AS(UPDATE merchant_funds SET payout_held=payout_held+4000 "
                   "WHERE id='merchant' AND posted-refund_held-payout_held>=4000 RETURNING id) SELECT count(*) FROM u;") == '1'
        assert sql("SELECT finish_refund('RF1');") == 'applied'
        assert sql("SELECT finish_refund('RF1');") == 'replayed'
        assert sql('SELECT count(*) FROM fund_operations;') == '1'
        assert sql('SELECT posted,refund_held,payout_held FROM merchant_funds;') == '4000|0|4000'
        sql('UPDATE merchant_funds SET posted=posted-payout_held,payout_held=0;')
        assert sql('SELECT posted,refund_held,payout_held FROM merchant_funds;') == '0|0|0'
        evidence['refund_recovery'] = {'refund_applied_once': True, 'approved_payout': 4000,
                                       'final_posted': 0, 'final_holds': 0}
    finally:
        if started:
            command([str(binary / 'pg_ctl'), '-D', str(data), '-m', 'fast', '-w', 'stop'])
            stopped = True
        else:
            stopped = True
        evidence['temporary_server_stopped'] = stopped
        if stopped:
            shutil.rmtree(run)
    args.evidence.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(evidence, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
