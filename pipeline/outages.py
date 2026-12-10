"""Step 5: detect outages as gaps of 25+ minutes without any run.cgi response (outages.pkl)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as CFG
os.chdir(CFG.WORK)
import pandas as pd
START, END = CFG.START, CFG.END
df=pd.read_pickle('req.pkl'); m=pd.read_pickle('minutes.pkl')
t=df.t.sort_values().reset_index(drop=True)
g=t.diff().dt.total_seconds()/60
o=pd.DataFrame({'start':t.shift()[g>=25],'end':t[g>=25],'minutes':g[g>=25]})
o=o[(o.start>=START)&(o.start<pd.Timestamp(END)+pd.Timedelta(days=1))]
allm=m.groupby('m').n.sum()
o['other_requests_in_gap']=[int(allm[(allm.index>s.floor('min'))&(allm.index<e.floor('min'))].sum()) for s,e in zip(o.start,o.end)]
# DST: clocks jump 02:00 -> 03:00 on the last Sunday of March, which looks like a 1-hour gap
o['note']=''
dst=(o.start.dt.month==3)&(o.start.dt.weekday==6)&(o.start.dt.day>=25)&(o.start.dt.hour.isin([1,2]))&(o.minutes<=90)
o.loc[dst,'note']='DST clock change (not an outage)'
o['kind']=o.other_requests_in_gap.map(lambda x:'Full blackout (no log lines at all)' if x==0 else 'Backend down (static files served, no run.cgi responses)')
o.loc[o.note!='','kind']='DST'
# gaps that cover days without any log file: we cannot tell an outage from a lost log
import json
info=json.load(open('extract_info.json')) if os.path.exists('extract_info.json') else {}
nolog=set(info.get('missing_log_days',[]))
if nolog:
    def covers(s,e):
        return any(d in nolog for d in pd.date_range(s.normalize(), e.normalize()).strftime('%Y-%m-%d'))
    m=[covers(s,e) and k!='DST' for s,e,k in zip(o.start,o.end,o.kind)]
    o.loc[m,'kind']='No log for these days (outage or lost log file)'
o.to_pickle('outages.pkl')
print(f"  {(o.kind!='DST').sum()} outages, {o[o.kind!='DST'].minutes.sum()/60:.1f} h")
