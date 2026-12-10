"""Step 1: read the raw Apache logs and ske_ip.jsonl, write a compact extract.

For every run.cgi request in the period it writes one line to work/<period>/requests.tsv.gz:
time, tz, method, endpoint, status, bytes, client class, referer class, UA hash, UA,
selected query parameters, salted IP hash, country.
Client IP and country come from ske_ip.jsonl, matched by timestamp (to the second) + URL.
It also writes per-minute request counts (all requests, incl. static files) to minutes.tsv.gz.
"""
import sys, os, gzip, re, json, hashlib, secrets, datetime as D, urllib.parse as up
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as C

LR = re.compile(r'^(\S+) \S+ \S+ \[([^\]]+)\] "([^"]*)" (\d{3}) (\S+) "([^"]*)" "([^"]*)"')
MON = re.compile(r'check_http|nagios|ITP-485|zabbix|uptime|monit|pingdom|statuscake', re.I)
BOT = re.compile(r'bot|crawl|spider|slurp|scrapy|archiver|facebookexternalhit|bytespider|semrush|ahrefs|petalbot|yandex|baidu|headless|phantom|lighthouse', re.I)
SCR = re.compile(r'python|curl|wget|libwww|java/|go-http|node|axios|okhttp|postman|httr|libcurl|^R |rcurl|perl|php|ruby|httpclient|aiohttp|requests|insomnia|powershell|dart', re.I)
MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
MI = {m: i + 1 for i, m in enumerate(MONTHS)}
KEEP = ('corpname', 'usesubcorp', 'q', 'pagesize', 'fromp', 'json', 'queryselector', 'iquery', 'cql', 'lemma', 'phrase', 'word', 'char',
        'default_attr', 'fcrit', 'wlattr', 'wltype', 'wlpat', 'cattr', 'cfromw', 'ctow', 'cbgrfns', 'csortfn', 'lpos', 'attrs', 'ref_corpname',
        'format', 'simple_n', 'ttattrs', 'wlminfreq', 'wlsort', 'ngr_size', 'include_nonwords', 'lemma_s')
LK = os.path.join(C.WORK, 'lookup')
PARTS = os.path.join(C.WORK, 'parts')


def day_of(ts):  # '14/Jan/2026:00:00:18 +0100' -> '20260114'
    return f"{ts[7:11]}{MI[ts[3:6]]:02d}{ts[0:2]}"


def uacls(ip, ua):
    if ip == '127.0.0.1' or MON.search(ua): return 'monitor'
    if BOT.search(ua): return 'bot'
    if SCR.search(ua) or ua in ('-', '', 'Mozilla/5.0'): return 'script'
    if 'Mozilla/' in ua or 'Opera' in ua: return 'browser'
    return 'other'


def ipclass(h):
    if h is None: return None
    if h.startswith(('10.', '192.168.', '127.')) or (h.startswith('172.') and 16 <= int(h.split('.')[1]) <= 31): return 'internal'
    if h.startswith('95.87.154.'): return 'internal'  # the proxy's own subnet
    return 'public'


def clean(s): return s.replace('\t', ' ').replace('\n', ' ')[:2000]


def build_lookup(days):
    """Split ske_ip.jsonl into per-day lookup files: md5(time+url) -> ip hash, country."""
    os.makedirs(LK, exist_ok=True)
    if not os.path.exists(C.SALT_FILE):
        open(C.SALT_FILE, 'w').write(secrets.token_hex(16))
    salt = open(C.SALT_FILE).read().strip()
    outs, n = {}, 0
    if not os.path.exists(C.JSONL):
        print('  WARNING: no', C.JSONL, '- continuing without IP/country'); return
    for line in open(C.JSONL, encoding='utf-8'):
        d = json.loads(line); dt = d['datetime']; day = day_of(dt)
        if day not in days: continue
        h = d['h']; k = ipclass(h)
        iph = hashlib.sha256((salt + h).encode()).hexdigest()[:12] if h else ''
        c = '(internal)' if k == 'internal' else (d['country'] or '(unknown)')
        key = hashlib.md5((dt[:20] + '|' + d['url']).encode()).hexdigest()[:16]
        if day not in outs: outs[day] = open(os.path.join(LK, day + '.tsv'), 'w', encoding='utf-8')
        outs[day].write(f"{key}\t{iph}\t{c}\n"); n += 1
    for o in outs.values(): o.close()
    print(f'  lookup: {n:,} IP records for {len(outs)} days')


def loadlk(day, cache):
    if day in cache: return cache[day]
    m = {}; p = os.path.join(LK, day + '.tsv')
    if os.path.exists(p):
        for l in open(p, encoding='utf-8'):
            k, i, c = l.rstrip('\n').split('\t'); m.setdefault(k, []).append((i, c))
    cache[day] = m; return m


def proc(fn):
    lo, hi = C.START.replace('-', ''), C.END.replace('-', '')
    o = gzip.open(os.path.join(PARTS, fn.replace('.gz', '.tsv.gz')), 'wt', compresslevel=3, encoding='utf-8')
    mins, cache = {}, {}
    st = {'bad': 0, 'cand': 0, 'matched': 0}
    for line in gzip.open(os.path.join(C.DATA_DIR, fn), 'rt', errors='replace'):
        r = LR.match(line)
        if not r: st['bad'] += 1; continue
        ip, ts, req, status, by, ref, ua = r.groups()
        day = day_of(ts)
        if not (lo <= day <= hi): continue
        t = f"{ts[7:11]}-{MI[ts[3:6]]:02d}-{ts[0:2]} {ts[12:20]}"
        uc = uacls(ip, ua)
        key = (t[:16], uc, status[0] + 'xx'); mins[key] = mins.get(key, 0) + 1
        parts = req.split(' ')
        if len(parts) < 2: continue
        meth, url = parts[0], parts[1]
        if '/run.cgi/' not in url: continue
        sp = up.urlsplit(url); ep = sp.path.rsplit('/', 1)[-1]
        qs = up.parse_qs(sp.query, keep_blank_values=True)
        d = {k: clean(v[0]) for k, v in qs.items() if k in KEEP}
        uah = hashlib.md5(ua.encode()).hexdigest()[:10]
        refc = 'ske' if 'clarin.si/ske' in ref else ('none' if ref == '-' else 'other')
        iph = cty = ''
        if 'corpname=' in url:
            st['cand'] += 1
            lst = loadlk(day, cache).get(hashlib.md5((ts[:20] + '|' + url).encode()).hexdigest()[:16])
            if lst: iph, cty = lst.pop(0); st['matched'] += 1
        o.write('\t'.join([t, ts[21:], meth, ep, status, by, uc, refc, uah, clean(ua)[:200], repr(d), iph, cty]) + '\n')
    o.close()
    with gzip.open(os.path.join(PARTS, fn.replace('.gz', '.min.tsv.gz')), 'wt', encoding='utf-8') as m:
        for (mm, uc, sc), n in mins.items(): m.write(f"{mm}\t{uc}\t{sc}\t{n}\n")
    return fn, st


def main():
    os.makedirs(PARTS, exist_ok=True)
    s, e = D.date.fromisoformat(C.START), D.date.fromisoformat(C.END)
    # access.log-YYYYMMDD holds the day before YYYYMMDD; take one file extra on each side
    want = [(s + D.timedelta(i)).strftime('%Y%m%d') for i in range(0, (e - s).days + 3)]
    files = [f'access.log-{d}.gz' for d in want if os.path.exists(os.path.join(C.DATA_DIR, f'access.log-{d}.gz'))]
    missing_files = [d for d in want[1:-1] if not os.path.exists(os.path.join(C.DATA_DIR, f'access.log-{d}.gz'))]
    # a missing file dated D means no data for day D-1
    missing = [(D.date(int(d[:4]), int(d[4:6]), int(d[6:])) - D.timedelta(1)).isoformat() for d in missing_files]
    print(f'  {len(files)} log files for {C.START} .. {C.END}' + (f'; NO LOG for {len(missing)} days: {", ".join(missing[:10])}{" ..." if len(missing) > 10 else ""}' if missing else ''))
    days = {(s + D.timedelta(i)).strftime('%Y%m%d') for i in range(-1, (e - s).days + 2)}
    build_lookup(days)
    tot = {'bad': 0, 'cand': 0, 'matched': 0}
    with Pool(C.WORKERS) as p:
        for fn, st in p.imap_unordered(proc, files):
            for k in tot: tot[k] += st[k]
    with open(os.path.join(C.WORK, 'requests.tsv.gz'), 'wb') as out:
        for fn in sorted(files):
            out.write(open(os.path.join(PARTS, fn.replace('.gz', '.tsv.gz')), 'rb').read())
    with open(os.path.join(C.WORK, 'minutes.tsv.gz'), 'wb') as out:
        for fn in sorted(files):
            out.write(open(os.path.join(PARTS, fn.replace('.gz', '.min.tsv.gz')), 'rb').read())
    rate = tot['matched'] / tot['cand'] if tot['cand'] else 0
    print(f"  corpus requests matched to IP file: {tot['matched']:,} / {tot['cand']:,} ({rate:.3%}); unparsable lines: {tot['bad']}")
    json.dump({'period': C.PERIOD, 'start': C.START, 'end': C.END, 'log_files': len(files), 'missing_log_days': missing,
               'ip_match_rate': round(rate, 5)}, open(os.path.join(C.WORK, 'extract_info.json'), 'w'))


if __name__ == '__main__':
    main()
