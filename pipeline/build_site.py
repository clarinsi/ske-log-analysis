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

# ---- Year-on-year highlights for the landing page (latest two periods that have summary tables) ----
def yoy_html():
    import html as H
    ps = sorted(p for p in CFG.PERIODS if os.path.exists(os.path.join(CFG.HERE, 'work', p, 'out', 'monthly.csv')))
    if len(ps) < 2: return ''
    a, b = ps[-2], ps[-1]
    rd = lambda p, t: pd.read_csv(os.path.join(CFG.HERE, 'work', p, 'out', t + '.csv'))
    ma, mb = rd(a, 'monthly'), rd(b, 'monthly'); la, lb = rd(a, 'location_summary').iloc[0], rd(b, 'location_summary').iloc[0]
    ca, cb = rd(a, 'corpora').set_index('corpus'), rd(b, 'corpora').set_index('corpus')
    oa, ob = rd(a, 'outages'), rd(b, 'outages')
    nolog = lambda o: o[o.kind.str.startswith('No log')].hours.sum()
    def pct(x, y): return (y - x) / x * 100 if x else 0
    def badge(x, y, mult_from=3, good_up=True):
        if x and y / x >= mult_from: t = f'×{y / x:.1f}'
        else: t = f'{pct(x, y):+.0f}%'.replace('-', '−')
        up = y >= x
        cls = 'up' if up == good_up else 'down'
        return f'<span class="chg {cls}">{t}</span>'
    fmt = lambda v: f'{int(round(v)):,}'
    wa, wb, aa, ab = ma.web_queries.sum(), mb.web_queries.sum(), ma.api_queries.sum(), mb.api_queries.sum()
    cqa, cqb = (ca.web_queries > 0).sum(), (cb.web_queries > 0).sum()
    da, db = oa.hours.sum() - nolog(oa), ob.hours.sum() - nolog(ob)
    cards = [
        ('Web queries', fmt(wb), badge(wa, wb), f'{fmt(wa)} a year earlier'),
        ('Script (API) queries', fmt(ab), badge(aa, ab), f'{fmt(aa)} a year earlier'),
        ('Distinct web IPs', fmt(lb.web_ips), badge(la.web_ips, lb.web_ips), f'{fmt(la.web_ips)} a year earlier'),
        ('Countries (web)', fmt(lb.web_countries), f'<span class="chg up">{int(lb.web_countries - la.web_countries):+d}</span>', f'{fmt(la.web_countries)} a year earlier'),
        ('Corpora used on the web', fmt(cqb), f'<span class="chg up">{int(cqb - cqa):+d}</span>', f'{fmt(cqa)} a year earlier'),
        ('Downtime detected', f'{db:.0f} h', badge(da, db, mult_from=99, good_up=False),
         f'{da:.0f} h a year earlier' + (f', plus {nolog(oa):.0f} h with no logs' if nolog(oa) else '')),
    ]
    cards_html = '\n'.join(f'<div class="card"><div class="k">{k}</div><div class="v">{v} {c}</div><div class="n">{n}</div></div>' for k, v, c, n in cards)
    # monthly web queries, both years, Dec..Nov
    W, Hh, L, R, T, B = 640, 210, 46, 12, 12, 26
    ya, yb = list(ma.web_queries), list(mb.web_queries)
    n = max(len(ya), len(yb)); top = max(ya + yb) * 1.1
    step = 10 ** (len(str(int(top))) - 1); top = (int(top / step) + 1) * step
    X = lambda i: L + i * (W - L - R) / (n - 1); Y = lambda v: T + (Hh - T - B) * (1 - v / top)
    pts = lambda ys: ' '.join(f'{X(i):.1f},{Y(v):.1f}' for i, v in enumerate(ys))
    months = [m[-2:] for m in mb.month]
    mon = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()
    grid = ''.join(f'<line x1="{L}" x2="{W - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="g"/><text x="{L - 6}" y="{Y(v) + 4:.1f}" text-anchor="end">{int(v / 1000)}k</text>' for v in range(0, int(top) + 1, next(t for t in (1000, 2000, 2500, 5000, 10000, 20000, 25000, 50000, 100000, 10**6, 10**7) if top / t <= 6)))
    xl = ''.join(f'<text x="{X(i):.1f}" y="{Hh - 6}" text-anchor="middle">{mon[int(m) - 1]}</text>' for i, m in enumerate(months))
    dots = lambda ys, c: ''.join(f'<circle cx="{X(i):.1f}" cy="{Y(v):.1f}" r="3" class="{c}"><title>{fmt(v)}</title></circle>' for i, v in enumerate(ys))
    chart = (f'<svg viewBox="0 0 {W} {Hh}" role="img" aria-label="Web queries per month, {a} and {b}">{grid}{xl}'
             f'<polyline points="{pts(ya)}" class="la"/>{dots(ya, "da")}<polyline points="{pts(yb)}" class="lb"/>{dots(yb, "db")}</svg>')
    # highlights
    hl = []
    ga, gb = rd(a, 'monthly_langgroup').sum(numeric_only=True), rd(b, 'monthly_langgroup').sum(numeric_only=True)
    ch = lambda x, y: f'{"grew" if y >= x else "fell"} by {abs(pct(x, y)):.0f}%'
    hl.append(f'Web queries on <b>Slovenian corpora</b> {ch(ga.web_sl, gb.web_sl)}, on <b>other South Slavic corpora</b> {ch(ga.web_southslav, gb.web_southslav)}. Script use grew most on South Slavic corpora ({fmt(ga.api_southslav)} → {fmt(gb.api_southslav)} queries).')
    idx = ca.index.union(cb.index)
    d = (cb.web_queries.reindex(idx).fillna(0) - ca.web_queries.reindex(idx).fillna(0)).sort_values()
    nm = lambda c: H.escape(str((cb.name.get(c) if c in cb.index else ca.name.get(c)) or c).split(' (')[0])
    up, dn = d.index[-1], d.index[0]
    hl.append(f'Biggest gain: <b>{nm(up)}</b> ({fmt(d[up]):s} more web queries); biggest drop: <b>{nm(dn)}</b> ({fmt(-d[dn])} fewer) – users are moving to newer corpus versions.'
              if nm(up).split()[0] == nm(dn).split()[0] else
              f'Biggest gain: <b>{nm(up)}</b> ({fmt(d[up])} more web queries); biggest drop: <b>{nm(dn)}</b> ({fmt(-d[dn])} fewer).')
    ka, kb = rd(a, 'countries').set_index('country'), rd(b, 'countries').set_index('country')
    ki = ka.index.union(kb.index).difference(['(internal)', '(unknown)', '(not matched)', 'Europe'])
    kd = (kb.web_queries.reindex(ki).fillna(0) - ka.web_queries.reindex(ki).fillna(0)).sort_values(ascending=False)
    hl.append('Most growth in web use from ' + ', '.join(f'<b>{H.escape(c)}</b> ({fmt(v):s})' for c, v in kd.head(3).items() if v > 0).replace('(', '(+') + '.')
    qa, qb = rd(a, 'query_types'), rd(b, 'query_types')
    cq = lambda q: float(q[(q.group == 'all') & (q.query_type == 'CQL')].web_pct.iloc[0]) if ((q.group == 'all') & (q.query_type == 'CQL')).any() else 0
    ca_, cb_ = cq(qa), cq(qb)
    hl.append(f'<b>CQL</b> queries make up {cb_:.1f}% of web concordance queries, {"up" if cb_ >= ca_ else "down"} from {ca_:.1f}%.')
    lab = lambda p: f'{D.date.fromisoformat(CFG.PERIODS[p][0]):%b %Y} – {D.date.fromisoformat(CFG.PERIODS[p][1]):%b %Y}'
    return f"""<section class="yoy">
  <h2>{lab(b)} compared with the year before</h2>
  <div class="cards">
{cards_html}
  </div>
  <div class="chart"><div class="legend"><span><i class="la"></i>{lab(a)}</span><span><i class="lb"></i>{lab(b)}</span></div><div class="ct">Web queries per month</div>{chart}</div>
  <ul class="hl">{''.join(f'<li>{h}</li>' for h in hl)}</ul>
</section>"""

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
landing = open(os.path.join(CFG.HERE, 'landing.html'), encoding='utf-8').read().replace('{{REPORT_LIST}}', '\n'.join(items)).replace('{{YOY}}', yoy_html())
open(os.path.join(CFG.SITE_ROOT, 'index.html'), 'w', encoding='utf-8').write(landing)
shutil.copyfile(os.path.join(CFG.HERE, 'clarinsi-logo.png'), os.path.join(CFG.SITE_ROOT, 'clarinsi-logo.png'))
print(f'  report written to {CFG.SITE}')
