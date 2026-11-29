"""Write evidence only AFTER successful Chronon upload and native fetch."""
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import json
import sys

root = Path(__file__).resolve().parents[1]
now = datetime.now(timezone.utc)
inputs = {}
variant = sys.argv[1] if len(sys.argv) > 1 else 'baseline'
if variant not in ('baseline', 'low'):
    raise SystemExit('variant must be baseline or low')
source = 'data/coach_movements.csv' if variant == 'baseline' else 'data/coach_movements_low.csv'
for name in (source, 'definitions/group_bys/coach/fund_activity.py', 'definitions/joins/coach/withdrawal.py'):
    inputs[name] = sha256((root / name).read_bytes()).hexdigest()
manifest = {
    'source_run_id': 'chronon-coach-' + now.strftime('%Y%m%dT%H%M%S%fZ'),
    'as_of': '2026-11-29T00:00:00Z',
    'batch_date': '2026-11-28',
    'computed_at': now.isoformat(),
    'chronon_group_by': 'coach.fund_activity.v1',
    'variant': variant,
    'input_digests': inputs,
}
path = root / 'evidence/materialization.json'
path.write_text(json.dumps(manifest, indent=2) + '\n')
print(json.dumps(manifest, indent=2))
