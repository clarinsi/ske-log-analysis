"""Compare the CLARIN.SI concordancers over all reporting periods: summary tables for skelog and noske.

(The numbers for ske itself come from its yearly reports, work/<period>/out.)
Reads the raw access logs of
  skelog  <DATA_DIR>/skelog/access.log-YYYYMMDD.gz   (NoSketchEngine with log-in and subcorpora)
  noske   <DATA_DIR>/noske/access.log-YYYYMMDD.gz    (older Bonito interface)
and writes small summary tables to work/compare/out/, used by build_site.py for the landing page.

The same rules are used for all three, so the numbers are comparable with each other.
No client IPs are available for these two, so:
  * a query = a request to a tool endpoint (concordance, wordlist, frequency, collocations ...);
    identical requests from the same user agent within 60 s count once; paging does not count;
  * server errors (5xx) are not counted;
  * web = browser user agent coming from the concordancer's own pages (skelog) or from any
    clarin.si / ijs.si page (noske); browser requests without a referer are counted apart
    ('noref') and left out, as they come mostly from crawlers posing as browsers;
    API = scripts and other clients; monitoring and declared bots are dropped;
  * noske: a browser user agent with more than CRAWL_LIMIT web queries in one day is treated
    as a disguised crawler and dropped (skelog needs a log-in, so this is not applied there);
  * per-day averages use only the days for which a log file exists;
  * web_night_pct = share of web queries made between 00:00 and 06:00 local time, a simple
    indicator of automated use (people rarely search at night; crawlers do not care).

Run:  python compare.py      (about 10-20 minutes for two years of logs)
"""
import sys, os, gzip, re, glob, json, hashlib, datetime as D, urllib.parse as up
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as C
from extract import LR, MI, uacls, day_of

CRAWL_LIMIT = 300
SOURCES = {'skelog': os.path.join(C.DATA_DIR, 'skelog'), 'noske': os.path.join(C.DATA_DIR, 'noske')}
REF = {'skelog': 'clarin.si/skelog', 'noske': None}
TOOL = {'concordance': 'Concordance', 'view': 'Concordance', 'first': 'Concordance',
        'wordlist': 'Wordlist', 'struct_wordlist': 'Wordlist', 'poswordlist': 'Wordlist', 'wordlist_form': None,
        'collx': 'Collocations', 'freqml': 'Frequency', 'freqs': 'Frequency', 'freqtt': 'Frequency', 'freq_distrib': 'Frequency',
        'extract_keywords': 'Keywords', 'translate_kwic': 'Parallel/translate', 'wsketch': 'Word sketch', 'thes': 'Thesaurus'}
SKIP = {'fromp', 'pagesize', 'navpos', 'viewmode', 'refs', 'attrs', 'ctxattrs', 'structs', 'attr_allpos', 'format', 'reload', 'usesubcorp'}
LO = min(a for a, b in C.PERIODS.values()).replace('-', '')
HI = max(b for a, b in C.PERIODS.values()).replace('-', '')
OUT = os.path.join(C.HERE, 'work', 'compare')


def proc(job):
    conc, path = job
    ref = REF[conc]
    agg, last, days, subc = {}, {}, {}, {}
    for line in gzip.open(path, 'rt', errors='replace'):
        r = LR.match(line)
        if not r: continue
        ip, ts, req, status, by, rf, ua = r.groups()
        day = day_of(ts)
        if not (LO <= day <= HI): continue
        days[day] = days.get(day, 0) + 1
        parts = req.split(' ')
        if len(parts) < 2 or '.cgi/' not in parts[1]: continue
        sp = up.urlsplit(parts[1]); ep = sp.path.rsplit('/', 1)[-1]
        if ep == 'subcorp' and parts[0] == 'POST' and status[0] in '23':
            subc[day] = subc.get(day, 0) + 1
        tool = TOOL.get(ep)
        if not tool or status[0] == '5': continue
        uc = uacls(ip, ua)
        if uc in ('monitor', 'bot'): continue
        if uc != 'browser': chan = 'api'
        elif ref: chan = 'web' if ref in rf else 'api'
        else: chan = 'web' if ('clarin.si' in rf or 'ijs.si' in rf) else ('noref' if rf == '-' else 'api')
        qs = up.parse_qsl(sp.query.replace(';', '&'), keep_blank_values=True)
        corp = next((v for k, v in qs if k == 'corpname'), '')[:60]
        key = hashlib.md5(repr(sorted((k, v) for k, v in qs if k not in SKIP)).encode()).hexdigest()
        uah = hashlib.md5(ua.encode()).hexdigest()[:10]
        sec = int(ts[12:14]) * 3600 + int(ts[15:17]) * 60 + int(ts[18:20])
        dk = (uah, ep, key)
        prev = last.get(dk); last[dk] = (day, sec)
        if prev and prev[0] == day and sec - prev[1] < 60: continue
        k = (day, conc, chan, uah, corp, tool, int(ts[12:14]) < 6)
        agg[k] = agg.get(k, 0) + 1
    return conc, agg, days, subc


def main():
    import pandas as pd
    jobs = []
    for conc, d in SOURCES.items():
        for f in sorted(glob.glob(os.path.join(d, 'access.log-*.gz'))):
            fd = os.path.basename(f)[11:19]
            if LO <= fd <= str(int(HI) + 1):   # file dated D holds day D-1; take one file extra
                jobs.append((conc, f))
    print(f'  {len(jobs)} log files')
    rows, dayrows, subrows = [], [], []
    with Pool(C.WORKERS) as p:
        for i, (conc, agg, days, subc) in enumerate(p.imap_unordered(proc, jobs, chunksize=4)):
            rows += [(*k, n) for k, n in agg.items()]
            dayrows += [(conc, d, n) for d, n in days.items()]
            subrows += [(conc, d, n) for d, n in subc.items()]
            if i % 100 == 0: print(f'  {i}/{len(jobs)}', flush=True)
    os.makedirs(os.path.join(OUT, 'out'), exist_ok=True)
    q = pd.DataFrame(rows, columns=['day', 'conc', 'chan', 'uah', 'corp', 'tool', 'night', 'n'])
    q = q.groupby(['day', 'conc', 'chan', 'uah', 'corp', 'tool', 'night'], as_index=False).n.sum()
    dl = pd.DataFrame(dayrows, columns=['conc', 'day', 'lines']).groupby(['conc', 'day'], as_index=False).lines.sum()
    sc = pd.DataFrame(subrows, columns=['conc', 'day', 'n']).groupby(['conc', 'day'], as_index=False).n.sum()
    # disguised crawlers: one browser UA with too many web queries on one day
    per = q[(q.chan == 'web') & (q.conc == 'noske')].groupby(['day', 'conc', 'uah']).n.transform('sum')
    q.loc[per[per > CRAWL_LIMIT].index, 'chan'] = 'crawler'

    def period(day):
        for p, (a, b) in C.PERIODS.items():
            if a.replace('-', '') <= day <= b.replace('-', ''): return p
    for t in (q, dl, sc): t['period'] = t.day.map(period)
    q, dl, sc = q[q.period.notna()], dl[dl.period.notna()], sc[sc.period.notna()]
    # a day counts as covered when its log has a reasonable number of lines
    dl = dl[dl.lines >= 50]
    q = q.merge(dl[['conc', 'day']], on=['conc', 'day'])
    q['month'] = q.day.str[:4] + '-' + q.day.str[4:6]

    out = lambda df, name: df.to_csv(os.path.join(OUT, 'out', name + '.csv'), index=False)
    s = q.pivot_table(index=['conc', 'period'], columns='chan', values='n', aggfunc='sum', fill_value=0).reset_index()
    for c in ('web', 'api', 'crawler', 'noref'):
        if c not in s: s[c] = 0
    days = dl.groupby(['conc', 'period']).size().rename('days').reset_index()
    s = s.merge(days, on=['conc', 'period'], how='right').fillna(0)
    s['web_per_day'] = (s.web / s.days).round(1)
    s['api_per_day'] = (s.api / s.days).round(1)
    w = q[q.chan == 'web']
    s = s.merge(w.groupby(['conc', 'period']).corp.nunique().rename('web_corpora').reset_index(), on=['conc', 'period'], how='left')
    s = s.merge((w[w.night].groupby(['conc', 'period']).n.sum() / w.groupby(['conc', 'period']).n.sum() * 100).round(1).rename('web_night_pct').reset_index(), on=['conc', 'period'], how='left')
    s = s.merge(sc.groupby(['conc', 'period']).n.sum().rename('subcorpora_created').reset_index(), on=['conc', 'period'], how='left').fillna(0)
    out(s, 'summary')
    m = w.groupby(['conc', 'month']).n.sum().rename('web').reset_index()
    md = dl.assign(month=dl.day.str[:4] + '-' + dl.day.str[4:6]).groupby(['conc', 'month']).size().rename('days').reset_index()
    m = md.merge(m, on=['conc', 'month'], how='left').fillna(0)
    m['web_per_day'] = (m.web / m.days).round(1)
    out(m, 'monthly')
    tc = w.groupby(['conc', 'period', 'corp']).n.sum().rename('web').reset_index()
    tc['share'] = (tc.web / tc.groupby(['conc', 'period']).web.transform('sum') * 100).round(1)
    tc = tc.sort_values(['conc', 'period', 'web'], ascending=[True, True, False]).groupby(['conc', 'period']).head(10)
    out(tc, 'top_corpora')
    tl = w.groupby(['conc', 'period', 'tool']).n.sum().rename('web').reset_index()
    tl['share'] = (tl.web / tl.groupby(['conc', 'period']).web.transform('sum') * 100).round(1)
    out(tl, 'tools')
    print(s.to_string())


if __name__ == '__main__':
    main()
