"""Local-only teaching bridge. Every read calls Chronon's SDK against MongoDB.

No SQL aggregation, fixture answers or persistent in-process feature cache.
Process-per-read is deliberately simple and is not production serving design.
"""
from datetime import datetime, timezone
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import subprocess

MANIFEST = Path('/evidence/materialization.json')
COMPUTE_LOCK = Path('/lab/.runtime/compute.lock')
JAVA = '/usr/local/openjdk-8/bin/java'
CLASSPATH = '/srv/coach-fetch:/srv/spark/spark_embedded.jar:/srv/onlineImpl/target/scala-2.12/mongo-online-impl-assembly-0.1.0-SNAPSHOT.jar'
FIELD_MAP = {'inflow_minor': 'inflow_amt_sum_1d', 'outflow_minor': 'outflow_amt_sum_1d'}

def timestamp(text):
    return datetime.fromisoformat(text.replace('Z', '+00:00'))

def read_features(request):
    if COMPUTE_LOCK.exists():
        raise RuntimeError('materialization is in progress')
    if request.get('feature_set_key') != 'subject_fund_activity_24h' or request.get('feature_set_version') != 1:
        raise ValueError('unknown feature set or version')
    if not set(request.get('feature_keys', [])).issubset(FIELD_MAP):
        raise ValueError('unknown feature key')
    subjects = request.get('subjects', [])
    if not 1 <= len(subjects) <= 8:
        raise ValueError('one to eight subjects required')
    manifest_text = MANIFEST.read_text()
    manifest = json.loads(manifest_text)
    if timestamp(request['cutoff']) < timestamp(manifest['as_of']):
        return {'snapshots': []}
    snapshots = []
    for subject in subjects:
        if subject.get('Type') != 'organization' or subject.get('Keys', {}).get('currency') != 'USD':
            raise ValueError('coach lesson supports organization / USD only')
        subject_id = subject['Keys']['subject_id']
        if not isinstance(subject_id, str) or len(subject_id) > 160:
            raise ValueError('invalid subject identifier')
        # Use the MATERIALIZED point, not a later request cutoff, as the SDK
        # query time. The serving layer decides whether that snapshot is stale.
        at_millis = int(timestamp(manifest['as_of']).timestamp() * 1000)
        process = subprocess.run(
            [JAVA, '-Xmx256m', '-cp', CLASSPATH, 'CoachFetch', subject_id, str(at_millis)],
            text=True, capture_output=True, timeout=40,
        )
        if process.returncode:
            print(process.stderr[-3000:], flush=True)
            raise RuntimeError('Chronon SDK fetch failed; inspect bridge log')
        lines = [line[len('COACH_FEATURE_JSON='):] for line in process.stdout.splitlines()
                 if line.startswith('COACH_FEATURE_JSON=')]
        if len(lines) != 1:
            raise RuntimeError('Chronon SDK did not return a feature object')
        raw = json.loads(lines[0])
        if COMPUTE_LOCK.exists() or MANIFEST.read_text() != manifest_text:
            raise RuntimeError('materialization changed during read; retry')
        print(json.dumps({'subject_id': subject_id, 'chronon_values': raw}), flush=True)
        if not raw or all(raw.get(name) is None for name in FIELD_MAP.values()):
            continue
        values = {key: raw[name] for key, name in FIELD_MAP.items()}
        if any(type(value) is not int for value in values.values()):
            raise RuntimeError('Chronon returned a missing or non-integer amount')
        fingerprint = sha256(json.dumps({'manifest': manifest, 'subject': subject, 'values': values}, sort_keys=True).encode()).hexdigest()
        snapshots.append({
            'feature_set_key': 'subject_fund_activity_24h', 'feature_set_version': 1,
            'subject': subject, 'as_of': manifest['as_of'], 'computed_at': manifest['computed_at'],
            'source_run_id': manifest['source_run_id'], 'content_fingerprint': fingerprint,
            'quality_status': 'passed', 'value_types': {key: 'int' for key in values}, 'values': values,
        })
    return {'snapshots': snapshots}

class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path != '/health':
            return self.reply(404, {'error': 'not found'})
        ready = MANIFEST.exists() and not COMPUTE_LOCK.exists()
        self.reply(200 if ready else 503, {'materialization_ready': ready})

    def do_POST(self):
        if self.path != '/v1/features/read':
            return self.reply(404, {'error': 'not found'})
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 32768:
                raise ValueError('invalid request length')
            self.reply(200, read_features(json.loads(self.rfile.read(size))))
        except (ValueError, KeyError) as exc:
            self.reply(400, {'error': str(exc)})
        except Exception as exc:
            print(repr(exc), flush=True)
            self.reply(503, {'error': 'feature read unavailable'})

if __name__ == '__main__':
    print('Chronon teaching bridge listening on :18087', flush=True)
    HTTPServer(('0.0.0.0', 18087), Handler).serve_forever()
