"""Separate processes prevent local/online configuration leaking between suites."""
from pathlib import Path
import subprocess,sys
root=Path(__file__).resolve().parent.parent
for suite in ['checks_online.py','checks_local.py','checks_sharing.py']:
 result=subprocess.run([sys.executable,str(root/'tests'/suite)],cwd=root)
 if result.returncode:raise SystemExit(result.returncode)
print('All backend and launcher checks passed.')
