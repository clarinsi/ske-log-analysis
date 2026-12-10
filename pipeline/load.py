"""Step 2: load the extract into pandas (req.pkl, minutes.pkl)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as CFG
os.chdir(CFG.WORK)
import pandas as pd, ast, json

COLS = 't tz meth ep st by uc refc uah ua params iph country'.split()
df = pd.read_csv('requests.tsv.gz', sep='\t', names=COLS, dtype=str, quoting=3, keep_default_na=False,
                 on_bad_lines='skip', encoding='utf-8', engine='c')
df = df[df.t.str.len() == 19]
# only the reporting period (the extract may contain a few lines just outside it)
df = df[(df.t >= CFG.START) & (df.t < (pd.Timestamp(CFG.END) + pd.Timedelta(days=1)).strftime('%Y-%m-%d'))]
P = df.pop('params').map(ast.literal_eval)
for k in ['corpname', 'json', 'q', 'pagesize', 'fromp']:
    df[k] = P.map(lambda d, k=k: d.get(k, ''))
df['other'] = P.map(lambda d: json.dumps({k: v for k, v in d.items() if k not in ('corpname', 'json', 'q', 'pagesize', 'fromp')}, ensure_ascii=False))
del P
df = df.rename(columns={'corpname': 'corp', 'json': 'js'})
df['t'] = pd.to_datetime(df['t']); df['st'] = df.st.astype(int)
for c in ['tz', 'meth', 'uc', 'refc', 'ua', 'pagesize', 'fromp']:  # repeated strings: saves memory
    df[c] = df[c].astype('category')
df = df.reset_index(drop=True)
df.to_pickle('req.pkl')
print(f'  {len(df):,} run.cgi requests, {df.t.min()} .. {df.t.max()}')
m = pd.read_csv('minutes.tsv.gz', sep='\t', names=['m', 'uc', 'sc', 'n'])
m['m'] = pd.to_datetime(m.m); m.to_pickle('minutes.pkl')
