"""Run the whole pipeline for one period.

    python run.py 2025-26              # all steps
    python run.py 2024-25 --from load  # skip log extraction (re-use work/<period>/requests.tsv.gz)

Periods are defined in config.py.
"""
import os, sys, subprocess, time, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
STEPS = ['extract', 'load', 'events', 'qfeat', 'outages', 'aggregate', 'build_site']

ap = argparse.ArgumentParser()
ap.add_argument('period')
ap.add_argument('--from', dest='start', default='extract', choices=STEPS)
ap.add_argument('--only', choices=STEPS)
a = ap.parse_args()

os.environ['NSK_PERIOD'] = a.period
sys.path.insert(0, HERE)
import config as CFG  # noqa: E402  (reads NSK_PERIOD)
if a.period not in CFG.PERIODS:
    sys.exit(f'Unknown period {a.period}; add it to PERIODS in config.py ({", ".join(CFG.PERIODS)})')
os.makedirs(CFG.WORK, exist_ok=True)

steps = [a.only] if a.only else STEPS[STEPS.index(a.start):]
print(f'Period {a.period}: {CFG.START} .. {CFG.END}; logs from {CFG.DATA_DIR}')
for s in steps:
    t = time.time()
    print(f'[{s}]', flush=True)
    r = subprocess.run([sys.executable, os.path.join(HERE, s + '.py')], cwd=CFG.WORK)
    if r.returncode:
        sys.exit(f'Step {s} failed')
    print(f'  done in {time.time() - t:.0f} s', flush=True)
print(f'Report: {os.path.join(CFG.SITE, "index.html")}')
