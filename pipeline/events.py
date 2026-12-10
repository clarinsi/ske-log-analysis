"""Step 3: classify web/API/monitor, collapse repeated requests into queries (events.pkl)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as CFG
os.chdir(CFG.WORK)
import pandas as pd, json, sys
from ctype import ctype, META
START, END = CFG.START, CFG.END
df=pd.read_pickle('req.pkl')
df=df[(df.t>=START)&(df.t<pd.Timestamp(END)+pd.Timedelta(days=1))].copy()
df['chan']='api'
df.loc[(df.uc=='browser')&(df.refc=='ske'),'chan']='web'
df.loc[df.uc.isin(['monitor']),'chan']='monitor'
df.loc[df.uc.isin(['bot']),'chan']='bot'
TOOL={'concordance':'Concordance','view':'Concordance','first':'Concordance',
 'wordlist':'Wordlist','struct_wordlist':'Wordlist','poswordlist':'Wordlist',
 'collx':'Collocations','freqml':'Frequency','freqs':'Frequency','freqtt':'Frequency','freq_distrib':'Frequency',
 'extract_keywords':'Keywords','translate_kwic':'Parallel/translate','wsketch':'Word sketch','thes':'Thesaurus'}
q=df[df.ep.isin(TOOL)&df.chan.isin(['web','api'])&(df.st<500)|(df.ep.isin(TOOL)&df.chan.isin(['web','api'])&(df.st>=500))].copy()
q['tool']=q.ep.map(TOOL)
# query key independent of paging
q['client']=q.uah+'|'+q.iph
q['key']=q.js.where(q.js!='',q.q)+'|'+q.other
q=q.sort_values(['client','corp','ep','key','t'])
same=(q.client==q.client.shift())&(q.corp==q.corp.shift())&(q.key==q.key.shift())&(q.tool==q.tool.shift())
gap=(q.t-q.t.shift()).dt.total_seconds()
q['new']=~(same&(gap<60))
ev=q[q.new].copy()
ev['ctype']=ev.corp.map(lambda c: ctype(c) if c else 'n/a')
ev.to_pickle('events.pkl'); df.to_pickle('req_period.pkl')
print(f'  {len(q):,} tool requests -> {len(ev):,} queries (web {(ev.chan=="web").sum():,}, API {(ev.chan=="api").sum():,})')
