"""Executed inside the Chronon container; edits only this lab's container."""
import json
from pathlib import Path
import shutil

root = Path('/srv/chronon')
for kind in ('group_bys', 'joins'):
    shutil.copytree(Path('/lab/definitions') / kind / 'coach', root / kind / 'coach', dirs_exist_ok=True)
teams = json.loads((root / 'teams.json').read_text())
teams['coach'] = {'description': 'Isolated local risk feature lesson', 'namespace': 'default'}
# The sample ships production defaults such as a 15GB driver. Replace these
# only inside our container; JOB_MODE and memory are bounded for this laptop.
small = {'EXECUTOR_CORES': '2', 'DRIVER_MEMORY': '1G', 'EXECUTOR_MEMORY': '1G',
         'PARALLELISM': '2', 'MAX_EXECUTORS': '1', 'JOB_MODE': 'local[2]'}
teams['default']['production'] = {mode: dict(small) for mode in ('backfill', 'upload', 'fetch', 'metadata-upload')}
(root / 'teams.json').write_text(json.dumps(teams, indent=2))
defaults = Path('/opt/spark/conf/spark-defaults.conf')
text = defaults.read_text()
if 'spark.sql.shuffle.partitions' not in text:
    text += '\nspark.sql.shuffle.partitions 2\nspark.default.parallelism 2\nspark.sql.session.timeZone UTC\nspark.shuffle.service.enabled false\n'
defaults.write_text(text)
print('Coach definitions copied; Spark bounded to local[2], 1GB driver, two shuffle partitions.')
