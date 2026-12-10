"""Step 7: turn the summary tables into a stand-alone report: site/<period>/index.html + data/*.json.

The report is static: open it through a web server (GitHub Pages, or `python -m http.server` locally).
Also writes site/index.html with links to every period built so far.
"""
import sys, os, json, glob, shutil, datetime as D
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as CFG

OUT = os.path.join(CFG.WORK, 'out')
DATA = os.path.join(CFG.SITE, 'data')
os.makedirs(DATA, exist_ok=True)

# Tables the page reads (out/<name>.csv -> data/<name>.json)
TABLES = ['monthly', 'corpora', 'outages', 'daily', 'daily_langgroup', 'monthly_langgroup', 'corpus_types', 'languages',
          'location_summary', 'countries', 'monthly_ips', 'country_language', 'query_types', 'query_length',
          'cql_attributes', 'operations', 'query_features', 'tools', 'heatmap_web']
if CFG.SHOW_API_CLIENTS:
    TABLES.append('api_clients')
else:
    p = os.path.join(DATA, 'api_clients.json')
    if os.path.exists(p): os.remove(p)

INLINE = {}
for t in TABLES:
    df = pd.read_csv(os.path.join(OUT, t + '.csv'), dtype={'map_id': str})
    rows = json.loads(df.to_json(orient='records'))
    INLINE[t] = rows
    with open(os.path.join(DATA, t + '.json'), 'w', encoding='utf-8') as f:
        json.dump(rows, f, ensure_ascii=False, separators=(',', ':'))
shutil.copyfile(CFG.WORLD, os.path.join(DATA, 'world_countries.json'))
INLINE['world_countries'] = json.load(open(CFG.WORLD, encoding='utf-8'))

# Fill in the page template
s, e = D.date.fromisoformat(CFG.START), D.date.fromisoformat(CFG.END)
long = lambda d: f'{d.day} {d:%B %Y}'
label = f'{s:%B %Y} – {e:%B %Y}'
info = {}
p = os.path.join(CFG.WORK, 'extract_info.json')
if os.path.exists(p): info = json.load(open(p))
notes = []
if info.get('missing_log_days'):
    md = info['missing_log_days']
    fmt = lambda d: f'{D.date.fromisoformat(d).day} {D.date.fromisoformat(d):%b %Y}'
    notes.append(f" No Apache log for {len(md)} day{'s' if len(md) > 1 else ''} ({', '.join(fmt(d) for d in md[:8])}{' …' if len(md) > 8 else ''}); those days show as zero and appear in the outage list.")
others = sorted(os.path.basename(os.path.dirname(x)) for x in glob.glob(os.path.join(CFG.SITE_ROOT, '*', 'index.html')))
others = [o for o in others if o != CFG.PERIOD]
links = ' Other periods: ' + ', '.join(f'<a href="../{o}/">{o}</a>' for o in others) + '.' if others else ''
corp_date = D.datetime.fromtimestamp(os.path.getmtime(CFG.CORPORA_JSON)).strftime('%-d %B %Y')
html = open(CFG.TEMPLATE, encoding='utf-8').read()
if not CFG.SHOW_API_CLIENTS:
    a, b = html.index('<!--API_CLIENTS_START-->'), html.index('<!--API_CLIENTS_END-->') + len('<!--API_CLIENTS_END-->')
    html = html[:a] + html[b:]
for k, v in {'PERIOD_LABEL': label, 'START_LONG': long(s), 'END_LONG': long(e), 'START': CFG.START, 'END': CFG.END,
             'DAYS': str((e - s).days + 1), 'GENERATED': D.date.today().isoformat(),
             'IP_MATCH': f"{info['ip_match_rate']:.3%}" if 'ip_match_rate' in info else 'n/a',
             'INLINE_DATA': json.dumps(INLINE, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/'),
             'DATA_NOTES': ''.join(notes), 'OTHER_PERIODS': links, 'CORPORA_DATE': corp_date}.items():
    html = html.replace('{{' + k + '}}', v)
with open(os.path.join(CFG.SITE, 'index.html'), 'w', encoding='utf-8') as f:
    f.write(html)

# Landing page listing all periods (template: landing.html)
periods = sorted((os.path.basename(os.path.dirname(x)) for x in glob.glob(os.path.join(CFG.SITE_ROOT, '*', 'index.html'))), reverse=True)
items = []
for i, p in enumerate(periods):
    if p in CFG.PERIODS:
        a, b = (D.date.fromisoformat(x) for x in CFG.PERIODS[p])
        lab = f'{a:%B %Y} – {b:%B %Y}'
    else:
        lab = p
    tag = 'latest' if i == 0 else p
    items.append(f'    <li><a href="{p}/"><b>{lab}</b><span{" class=\"new\"" if i == 0 else ""}>{tag} →</span></a></li>')
landing = open(os.path.join(CFG.HERE, 'landing.html'), encoding='utf-8').read().replace('{{REPORT_LIST}}', '\n'.join(items))
open(os.path.join(CFG.SITE_ROOT, 'index.html'), 'w', encoding='utf-8').write(landing)
shutil.copyfile(os.path.join(CFG.HERE, 'clarinsi-logo.png'), os.path.join(CFG.SITE_ROOT, 'clarinsi-logo.png'))
print(f'  report written to {CFG.SITE}')
