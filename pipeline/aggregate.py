"""Step 6: all summary tables for the report (out/*.csv)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as CFG
os.chdir(CFG.WORK)
import pandas as pd, numpy as np, json, re, sys, collections
from ctype import ctype, META
START, END = CFG.START, CFG.END
os.makedirs('out', exist_ok=True)
ev=pd.read_pickle('events.pkl'); conc=pd.read_pickle('conc.pkl'); req=pd.read_pickle('req_period.pkl'); out=pd.read_pickle('outages.pkl')
O='out/'
ev['date']=ev.t.dt.strftime('%Y-%m-%d')
# daily
ev['k']=ev.chan+'_'+np.where(ev.tool=='Concordance','conc','other')
d=ev.groupby(['date','k']).size().unstack(fill_value=0)
idx=pd.date_range(START,END).strftime('%Y-%m-%d'); d=d.reindex(idx,fill_value=0)
d['web_total']=d.web_conc+d.web_other; d['api_total']=d.api_conc+d.api_other; d['total']=d.web_total+d.api_total
e5=req[req.st>=500].groupby(req.t.dt.strftime('%Y-%m-%d')).size(); d['timeouts_5xx']=e5.reindex(idx,fill_value=0).astype(int)
# outage minutes per day
om=pd.Series(0.0,index=idx)
for r in out[out.kind!='DST'].itertuples():
    for day in pd.date_range(r.start.normalize(), r.end.normalize()):
        a=max(r.start,day); b=min(r.end,day+pd.Timedelta(days=1)); om[day.strftime('%Y-%m-%d')]+=(b-a).total_seconds()/60
d['outage_minutes']=om.round(0).astype(int)
d.index.name='date'; d=d.reset_index()
d['web_7day_avg']=d.web_total.rolling(7,min_periods=1).mean().round(1)
d['weekday']=pd.to_datetime(d.date).dt.day_name()
d[['date','weekday','web_conc','web_other','web_total','web_7day_avg','api_conc','api_other','api_total','total','timeouts_5xx','outage_minutes']].to_csv(O+'daily.csv',index=False)
# language groups: Slovenian vs other South Slavic corpora
SSL={'Croatian','Serbian','Bosnian','Montenegrin','Macedonian','Bulgarian','Serbo-Croatian','Bosnian, Croatian, Montenegrin, Serbian'}
def lgroup(c):
    m=META.get(c)
    if not m: return 'other'
    l=m['language_name']
    return 'sl' if l=='Slovenian' else ('southslav' if l in SSL else 'other')
ev['lgroup']=ev.corp.map(lgroup)
lg_=ev[ev.corp!=''].groupby(['date','chan','lgroup']).size().unstack(['chan','lgroup'],fill_value=0)
lg_.columns=[f'{a}_{b}' for a,b in lg_.columns]
lg_=lg_.reindex(idx,fill_value=0)
for ch in ['web','api']:
    for g in ['sl','southslav','other']:
        col=f'{ch}_{g}'
        if col not in lg_: lg_[col]=0
lg_.index.name='date'; lg_=lg_.reset_index()
for g in ['sl','southslav','other']:
    lg_[f'web_{g}_7day_avg']=lg_[f'web_{g}'].rolling(7,min_periods=1).mean().round(1)
lg_[['date','web_sl','web_southslav','web_other','web_sl_7day_avg','web_southslav_7day_avg','web_other_7day_avg','api_sl','api_southslav','api_other']].to_csv(O+'daily_langgroup.csv',index=False)
lm=ev[ev.corp!=''].assign(month=ev.t.dt.strftime('%Y-%m')).groupby(['month','chan','lgroup']).size().unstack(['chan','lgroup'],fill_value=0)
lm.columns=[f'{a}_{b}' for a,b in lm.columns]; lm.index.name='month'
lm[['web_sl','web_southslav','web_other','api_sl','api_southslav','api_other']].reset_index().to_csv(O+'monthly_langgroup.csv',index=False)
# monthly
ev['month']=ev.t.dt.strftime('%Y-%m')
mo=ev.groupby(['month','chan']).size().unstack(fill_value=0).rename(columns={'web':'web_queries','api':'api_queries'})
mo['total']=mo.sum(axis=1); mo['days']=pd.Series(idx.str[:7]).value_counts().reindex(mo.index).values
mo['web_per_day']=(mo.web_queries/mo.days).round(0).astype(int); mo['api_per_day']=(mo.api_queries/mo.days).round(0).astype(int)
mo.reset_index().to_csv(O+'monthly.csv',index=False)
# corpora
ev['ctype']=ev.corp.map(lambda c: ctype(c) if c else 'n/a')
cw=conc[conc.chan=='web']
g=ev[ev.corp!=''].groupby('corp')
cs=pd.DataFrame({'web_queries':ev[(ev.chan=='web')&(ev.corp!='')].groupby('corp').size(),'api_queries':ev[(ev.chan=='api')&(ev.corp!='')].groupby('corp').size()}).fillna(0).astype(int)
cs['total']=cs.web_queries+cs.api_queries
cs['web_share_pct']=(100*cs.web_queries/cs.web_queries.sum()).round(2)
cs['web_cql_pct']=(100*cw[cw.qtype=='CQL'].groupby('corp').size()/cw.groupby('corp').size()).reindex(cs.index).round(1)
cs['web_days_active']=ev[(ev.chan=='web')&(ev.corp!='')].groupby('corp').date.nunique().reindex(cs.index).fillna(0).astype(int)
cs['timeouts_5xx']=req[(req.st>=500)&(req.corp!='')].groupby('corp').size().reindex(cs.index).fillna(0).astype(int)
cs['name']=[META[c]['name'] if c in META else '(not in current corpus list)' for c in cs.index]
cs['language']=[META[c]['language_name'] if c in META else '' for c in cs.index]
cs['type']=[ctype(c) for c in cs.index]
cs['tokens_millions']=[round(META[c]['sizes']['tokencount']/1e6,1) if c in META and META[c].get('sizes') and META[c]['sizes'].get('tokencount') else None for c in cs.index]
cs=cs.sort_values('web_queries',ascending=False); cs.index.name='corpus'
cs=cs[cs.total>=1]
cs.reset_index()[['corpus','name','type','language','tokens_millions','web_queries','web_share_pct','api_queries','total','web_cql_pct','web_days_active','timeouts_5xx']].to_csv(O+'corpora.csv',index=False)
# corpus types
listed=collections.Counter(ctype(c) for c in META)
ct=pd.DataFrame({'web_queries':ev[(ev.chan=='web')&(ev.corp!='')].groupby('ctype').size(),'api_queries':ev[(ev.chan=='api')&(ev.corp!='')].groupby('ctype').size()}).fillna(0).astype(int)
ct['corpora_listed']=[listed.get(t,0) for t in ct.index]
ct['corpora_queried_web']=ev[(ev.chan=='web')&(ev.corp!='')].groupby('ctype').corp.nunique().reindex(ct.index).fillna(0).astype(int)
ct['web_share_pct']=(100*ct.web_queries/ct.web_queries.sum()).round(1); ct['api_share_pct']=(100*ct.api_queries/ct.api_queries.sum()).round(1)
ct=ct.sort_values('web_queries',ascending=False); ct.index.name='corpus_type'; ct.reset_index().to_csv(O+'corpus_types.csv',index=False)
# type by month web
tm=ev[(ev.chan=='web')&(ev.corp!='')].groupby(['month','ctype']).size().unstack(fill_value=0)
tm.reset_index().to_csv(O+'type_by_month_web.csv',index=False)
# languages
ev['lang']=ev.corp.map(lambda c: META[c]['language_name'] if c in META else 'Unlisted')
lg=pd.DataFrame({'web_queries':ev[(ev.chan=='web')&(ev.corp!='')].groupby('lang').size(),'api_queries':ev[(ev.chan=='api')&(ev.corp!='')].groupby('lang').size()}).fillna(0).astype(int).sort_values('web_queries',ascending=False)
lg.index.name='language'; lg.reset_index().to_csv(O+'languages.csv',index=False)
# tools
tl=ev.groupby(['tool','chan']).size().unstack(fill_value=0).rename(columns={'web':'web_queries','api':'api_queries'}).sort_values('web_queries',ascending=False)
tl.index.name='tool'; tl.reset_index().to_csv(O+'tools.csv',index=False)
# query types
LAB={'?':'Unknown (query in POST body)'}
qt=conc.assign(qtype=conc.qtype.replace(LAB)).groupby(['qtype','chan']).size().unstack(fill_value=0).rename(columns={'web':'web_queries','api':'api_queries'})
qt['web_pct']=(100*qt.web_queries/qt.web_queries.sum()).round(1); qt['api_pct']=(100*qt.api_queries/qt.api_queries.sum()).round(1)
qt=qt.sort_values('web_queries',ascending=False); qt.index.name='query_type'; qt.reset_index().to_csv(O+'query_types.csv',index=False)
# query type by month (web)
qm=conc[conc.chan=='web'].assign(month=conc.t.dt.strftime('%Y-%m')).groupby(['month','qtype']).size().unstack(fill_value=0)
qm.rename(columns=LAB).reset_index().to_csv(O+'query_types_by_month_web.csv',index=False)
# CQL attributes
rows=[]
for ch in ['web','api']:
    x=conc[(conc.chan==ch)&(conc.qtype=='CQL')]; a=collections.Counter(t for s in x['attrs'] for t in s.split('|') if t)
    for k,v in a.items(): rows.append((k,ch,v,round(100*v/len(x),1)))
at=pd.DataFrame(rows,columns=['attribute','chan','n','pct']).pivot_table(index='attribute',columns='chan',values=['n','pct'],fill_value=0)
at.columns=[f'{b}_cql_{a}'.replace('_n','_queries').replace('cql_pct','pct_of_cql') for a,b in at.columns]
at=at.sort_values('web_cql_queries',ascending=False); at=at[(at.web_cql_queries>=50)|(at.api_cql_queries>=200)]
at.index.name='attribute'; at.reset_index().to_csv(O+'cql_attributes.csv',index=False)
# features
fr=[]
for ch in ['web','api']:
    x=conc[conc.chan==ch]; cq=x[x.qtype=='CQL']
    fr+= [(ch,'Concordance queries',len(x),100.0),
          (ch,'Uses regex / wildcards',int(x.regex.sum()),round(100*x.regex.mean(),1)),
          (ch,'CQL with structure constraint (within/containing/<s>)',int(cq.within.sum()),round(100*len(cq) and 100*cq.within.mean(),1)),
          (ch,'Followed by a filter/sort/sample operation',int(x.has_ops.sum()),round(100*x.has_ops.mean(),1)),
          (ch,'Multi-word query (2+ tokens)',int((x.ntok>=2).sum()),round(100*(x.ntok>=2).mean(),1))]
pd.DataFrame(fr,columns=['chan','feature','queries','pct']).to_csv(O+'query_features.csv',index=False)
# ntok
nt=conc.assign(tokens=conc.ntok.clip(upper=6).map(lambda v:'6+' if v>=6 else str(v))).groupby(['tokens','chan']).size().unstack(fill_value=0)
nt=nt.rename(columns={'web':'web_queries','api':'api_queries'}); nt.index.name='tokens'; nt.reset_index().to_csv(O+'query_length.csv',index=False)
# ops
rows=[]
for ch in ['web','api']:
    o=collections.Counter(t for s in conc[conc.chan==ch].ops for t in s.split('|') if t)
    for k,v in o.items(): rows.append((k,ch,v))
op=pd.DataFrame(rows,columns=['operation','chan','n']).pivot_table(index='operation',columns='chan',values='n',fill_value=0).rename(columns={'web':'web_count','api':'api_count'}).sort_values('web_count',ascending=False)
op.index.name='operation'; op.reset_index().to_csv(O+'operations.csv',index=False)
# heatmap web
w=ev[ev.chan=='web']; w=w.assign(dow=w.t.dt.dayofweek,hour=w.t.dt.hour)
nweeks=len(idx)/7
hm=w.groupby(['dow','hour']).size().reset_index(name='queries'); hm['avg_per_hour']=(hm.queries/nweeks).round(1)
hm['day']=hm.dow.map(dict(enumerate(['Mon','Tue','Wed','Thu','Fri','Sat','Sun'])))
hm.to_csv(O+'heatmap_web.csv',index=False)
# api clients
a=ev[ev.chan=='api'].copy()
a['client']=a.ua.str.replace(r'[\w.+-]+@[\w-]+\.[\w.]+','(email removed)',regex=True).str.slice(0,70)
ac=a.groupby('client').agg(queries=('t','size'),first_seen=('date','min'),last_seen=('date','max'),active_days=('date','nunique'),corpora=('corp','nunique'),top_corpus=('corp',lambda s:s.value_counts().index[0])).sort_values('queries',ascending=False)
ac['share_pct']=(100*ac.queries/ac.queries.sum()).round(1)
ac.head(25).reset_index().to_csv(O+'api_clients.csv',index=False)
# outages
oo=out[out.kind!='DST'].copy()
oo['start']=oo.start.dt.strftime('%Y-%m-%d %H:%M'); oo['end']=oo.end.dt.strftime('%Y-%m-%d %H:%M'); oo['minutes']=oo.minutes.round(0).astype(int)
oo['hours']=(oo.minutes/60).round(1)
oo[['start','end','minutes','hours','kind','other_requests_in_gap']].rename(columns={'other_requests_in_gap':'static_requests_during_gap'}).to_csv(O+'outages.csv',index=False)

# ---------- location (client IP hash + country from ske_ip.jsonl) ----------
ev['country']=ev.country.replace('','(not matched)')
SPECIAL={'(internal)','(unknown)','(not matched)'}
real=~ev.country.isin(SPECIAL)
w=ev[ev.chan=='web']; a=ev[ev.chan=='api']
co=pd.DataFrame({'web_queries':w.groupby('country').size(),'api_queries':a.groupby('country').size(),
  'web_ips':w[w.iph!=''].groupby('country').iph.nunique(),'api_ips':a[a.iph!=''].groupby('country').iph.nunique()}).fillna(0).astype(int)
co['web_pct']=(100*co.web_queries/co.web_queries.sum()).round(2); co['api_pct']=(100*co.api_queries/co.api_queries.sum()).round(2)
wl=w[w.corp!=''].groupby(['country','lgroup']).size().unstack(fill_value=0)
for g in ['sl','southslav','other']:
    co[f'web_{g}_pct']=(100*wl.get(g,0)/wl.sum(axis=1)).reindex(co.index).round(1)
co['top_corpus_web']=w[w.corp!=''].groupby('country').corp.agg(lambda s:s.value_counts().index[0]).reindex(co.index)
co=co.sort_values('web_queries',ascending=False); co.index.name='country'
co.reset_index()[['country','web_queries','web_pct','web_ips','api_queries','api_pct','api_ips','web_sl_pct','web_southslav_pct','web_other_pct','top_corpus_web']].to_csv(O+'countries.csv',index=False)
# monthly distinct IPs and coverage
ev['month']=ev.t.dt.strftime('%Y-%m')
mi=pd.DataFrame({'web_ips':w[w.iph!=''].assign(month=w.t.dt.strftime('%Y-%m')).groupby('month').iph.nunique(),
  'api_ips':a[a.iph!=''].assign(month=a.t.dt.strftime('%Y-%m')).groupby('month').iph.nunique(),
  'web_countries':w[real[w.index]].assign(month=w.t.dt.strftime('%Y-%m')).groupby('month').country.nunique(),
  'country_known_pct':(100*ev.assign(r=real).groupby('month').r.mean()).round(1)}).fillna(0)
mi.index.name='month'; mi.reset_index().to_csv(O+'monthly_ips.csv',index=False)
# summary
summ=pd.DataFrame([{'web_ips':w[w.iph!=''].iph.nunique(),'api_ips':a[a.iph!=''].iph.nunique(),
  'web_countries':w[real[w.index]].country.nunique(),'country_known_pct':round(100*real.mean(),2),
  'matched_pct':round(100*(ev.country!='(not matched)').mean(),3)}])
summ.to_csv(O+'location_summary.csv',index=False)
# corpora: country columns
cc=pd.read_csv(O+'corpora.csv')
wr=w[(w.corp!='')&real[w.index]]
cn=wr.groupby('corp').country.nunique(); tc=wr.groupby('corp').country.agg(lambda s:s.value_counts().index[0]); tp=wr.groupby('corp').country.agg(lambda s:round(100*s.value_counts().iloc[0]/len(s),1))
cc['web_countries']=cc.corpus.map(cn).fillna(0).astype(int); cc['top_country_web']=cc.corpus.map(tc); cc['top_country_pct']=cc.corpus.map(tp)
cc.to_csv(O+'corpora.csv',index=False)
# api clients: country columns
ac=pd.read_csv(O+'api_clients.csv')
a2=a.copy(); a2['client']=a2.ua.str.replace(r'[\w.+-]+@[\w-]+\.[\w.]+','(email removed)',regex=True).str.slice(0,70)
ac['ips']=ac.client.map(a2[a2.iph!=''].groupby('client').iph.nunique()).fillna(0).astype(int)
ac['top_country']=ac.client.map(a2[real[a2.index]].groupby('client').country.agg(lambda s:s.value_counts().index[0]))
ac.to_csv(O+'api_clients.csv',index=False)

# ---------- views by language group: all / Slovenian / other South Slavic ----------
conc['lgroup']=conc.corp.map(lgroup)
EUROPE={'Albania','Austria','Belarus','Belgium','Bosnia and Herzegovina','Bulgaria','Croatia','Cyprus','Czechia','Denmark','Estonia','Europe','Finland','France','Germany','Gibraltar','Greece','Hungary','Iceland','Ireland','Italy','Kosovo','Latvia','Lithuania','Luxembourg','Malta','Moldova','Montenegro','North Macedonia','Norway','Poland','Portugal','Romania','Russia','Serbia','Slovakia','Slovenia','Spain','Sweden','Switzerland','The Netherlands','Ukraine','United Kingdom','Andorra','Liechtenstein','Monaco','San Marino','Vatican City','Faroe Islands','Isle of Man','Jersey','Guernsey','Åland'}
GROUPS=[('all',None),('sl','sl'),('southslav','southslav')]
LAB={'?':'Unknown (query in POST body)'}
listed_by=collections.Counter((lgroup(c),ctype(c)) for c in META)
out_ct=[];out_qt=[];out_len=[];out_at=[];out_op=[];out_fe=[];out_hm=[];out_tl=[]
for gname,gsel in GROUPS:
    E=ev if gsel is None else ev[ev.lgroup==gsel]
    Cc=conc if gsel is None else conc[conc.lgroup==gsel]
    # corpus types
    Ec=E[E.corp!='']
    ct=pd.DataFrame({'web_queries':Ec[Ec.chan=='web'].groupby('ctype').size(),'api_queries':Ec[Ec.chan=='api'].groupby('ctype').size()}).fillna(0).astype(int)
    ct['web_share_pct']=(100*ct.web_queries/max(1,ct.web_queries.sum())).round(1); ct['api_share_pct']=(100*ct.api_queries/max(1,ct.api_queries.sum())).round(1)
    ct['corpora_listed']=[sum(v for (lg,t),v in listed_by.items() if t==ty and (gsel is None or lg==gsel)) for ty in ct.index]
    ct['corpora_queried_web']=Ec[Ec.chan=='web'].groupby('ctype').corp.nunique().reindex(ct.index).fillna(0).astype(int)
    ct=ct.sort_values('web_queries',ascending=False); ct.index.name='corpus_type'; ct=ct.reset_index(); ct.insert(0,'group',gname); out_ct.append(ct)
    # tools
    tl=E.groupby(['tool','chan']).size().unstack(fill_value=0).reindex(columns=['web','api'],fill_value=0).rename(columns={'web':'web_queries','api':'api_queries'}).sort_values('web_queries',ascending=False)
    tl.index.name='tool'; tl=tl.reset_index(); tl.insert(0,'group',gname); out_tl.append(tl)
    # query types
    qt=Cc.assign(qtype=Cc.qtype.replace(LAB)).groupby(['qtype','chan']).size().unstack(fill_value=0).reindex(columns=['web','api'],fill_value=0).rename(columns={'web':'web_queries','api':'api_queries'})
    qt['web_pct']=(100*qt.web_queries/max(1,qt.web_queries.sum())).round(1); qt['api_pct']=(100*qt.api_queries/max(1,qt.api_queries.sum())).round(1)
    qt=qt.sort_values('web_queries',ascending=False); qt.index.name='query_type'; qt=qt.reset_index(); qt.insert(0,'group',gname); out_qt.append(qt)
    # length
    nt=Cc.assign(tokens=Cc.ntok.clip(upper=6).map(lambda v:'6+' if v>=6 else str(v))).groupby(['tokens','chan']).size().unstack(fill_value=0).reindex(columns=['web','api'],fill_value=0)
    nt=nt.rename(columns={'web':'web_queries','api':'api_queries'}); nt.index.name='tokens'; nt=nt.reset_index(); nt.insert(0,'group',gname); out_len.append(nt)
    # CQL attributes (web)
    x=Cc[(Cc.chan=='web')&(Cc.qtype=='CQL')]; a=collections.Counter(t for s in x['attrs'] for t in s.split('|') if t)
    xa=Cc[(Cc.chan=='api')&(Cc.qtype=='CQL')]; aa=collections.Counter(t for s in xa['attrs'] for t in s.split('|') if t)
    at=pd.DataFrame([{'group':gname,'attribute':k,'web_cql_queries':v,'web_pct_of_cql':round(100*v/max(1,len(x)),1),'api_cql_queries':aa.get(k,0),'api_pct_of_cql':round(100*aa.get(k,0)/max(1,len(xa)),1)} for k,v in a.most_common(15)])
    out_at.append(at)
    # operations
    ow=collections.Counter(t for s in Cc[Cc.chan=='web'].ops for t in s.split('|') if t); oa=collections.Counter(t for s in Cc[Cc.chan=='api'].ops for t in s.split('|') if t)
    out_op.append(pd.DataFrame([{'group':gname,'operation':k,'web_count':ow.get(k,0),'api_count':oa.get(k,0)} for k in sorted(set(ow)|set(oa),key=lambda k:-ow.get(k,0))]))
    # features
    for ch in ['web','api']:
        x=Cc[Cc.chan==ch]; cq=x[x.qtype=='CQL']; n=max(1,len(x))
        out_fe.append(pd.DataFrame([(gname,ch,'Concordance queries',len(x),100.0),
          (gname,ch,'Uses regex / wildcards',int(x.regex.sum()),round(100*x.regex.sum()/n,1)),
          (gname,ch,'CQL with structure constraint (within/containing/<s>)',int(cq.within.sum()),round(100*cq.within.sum()/max(1,len(cq)),1)),
          (gname,ch,'Followed by a filter/sort/sample operation',int(x.has_ops.sum()),round(100*x.has_ops.sum()/n,1)),
          (gname,ch,'Multi-word query (2+ tokens)',int((x.ntok>=2).sum()),round(100*(x.ntok>=2).sum()/n,1))],columns=['group','chan','feature','queries','pct']))
    # heatmap (web)
    w_=E[E.chan=='web']
    if gsel is not None: w_=w_[w_.country.isin(EUROPE)]   # language views: European clients only
    w_=w_.assign(dow=w_.t.dt.dayofweek,hour=w_.t.dt.hour)
    hm=w_.groupby(['dow','hour']).size().reindex(pd.MultiIndex.from_product([range(7),range(24)],names=['dow','hour']),fill_value=0).reset_index(name='queries')
    hm['avg_per_hour']=(hm.queries/nweeks).round(2); hm['day']=hm.dow.map(dict(enumerate(['Mon','Tue','Wed','Thu','Fri','Sat','Sun']))); hm.insert(0,'group',gname); out_hm.append(hm)
pd.concat(out_ct).to_csv(O+'corpus_types.csv',index=False)
pd.concat(out_tl).to_csv(O+'tools.csv',index=False)
pd.concat(out_qt).to_csv(O+'query_types.csv',index=False)
pd.concat(out_len).to_csv(O+'query_length.csv',index=False)
pd.concat(out_at).to_csv(O+'cql_attributes.csv',index=False)
pd.concat(out_op).to_csv(O+'operations.csv',index=False)
pd.concat(out_fe).to_csv(O+'query_features.csv',index=False)
pd.concat(out_hm).to_csv(O+'heatmap_web.csv',index=False)

# ---------- heat map: client country x corpus language (web) ----------
wc=ev[(ev.chan=='web')&(ev.corp!='')&(~ev.country.isin(SPECIAL))].copy()
wc['clang']=wc.corp.map(lambda c: META[c]['language_name'] if c in META else 'Unlisted')
SS_C=['Slovenia','Croatia','Bosnia and Herzegovina','Serbia','Montenegro','North Macedonia','Bulgaria']
SS_L=['Slovenian','Croatian','Bosnian','Serbian','Montenegrin','Macedonian','Bulgarian']
RARE_L={'Serbo-Croatian','Bosnian, Croatian, Montenegrin, Serbian'}  # hardly used: grouped under Other languages
cvc=wc.country.value_counts(); lvc=wc.clang.value_counts()
topc=[c for c in SS_C if c in cvc.index]+[c for c in cvc.index if c not in SS_C and c!='Europe'][:12]
topl=[l for l in SS_L if l in lvc.index]+[l for l in lvc.index if l not in SS_L and l not in RARE_L][:8]
wc['crow']=wc.country.where(wc.country.isin(topc),'Other countries'); wc['lcol']=wc.clang.where(wc.clang.isin(topl),'Other languages')
mx=wc.groupby(['crow','lcol']).size().rename('web_queries').reset_index()
rowt=mx.groupby('crow').web_queries.transform('sum'); colt=mx.groupby('lcol').web_queries.transform('sum')
mx['pct_of_country']=(100*mx.web_queries/rowt).round(1); mx['pct_of_language']=(100*mx.web_queries/colt).round(1)
mx['country_order']=mx.crow.map({c:i for i,c in enumerate(topc+['Other countries'])}); mx['language_order']=mx.lcol.map({l:i for i,l in enumerate(topl+['Other languages'])})
mx=mx.rename(columns={'crow':'country','lcol':'language'}).sort_values(['country_order','language_order'])
mx['language']=mx.language.replace({'Bosnian, Croatian, Montenegrin, Serbian':'BCMS (combined)'})
mx.to_csv(O+'country_language.csv',index=False)

# ---------- map ids for the world map (ISO 3166 numeric, as in Natural Earth / world-atlas) ----------
ISO=dict(pd.read_csv(CFG.COUNTRY_ISO,dtype=str,keep_default_na=False).values)
def mapid(c):
    if c.startswith('(') or c=='Europe': return ''
    return ISO.get(c,'')
cm=pd.read_csv(O+'countries.csv'); cm['map_id']=cm.country.map(mapid)
cm.to_csv(O+'countries.csv',index=False)
um=cm[(cm.map_id=='')&~cm.country.str.startswith('(')&(cm.country!='Europe')].country.tolist()
if um: print('  countries not on the map (add to country_iso.csv):', um)

# ---------- top corpora per country: up to 3 when the country is active (>=500 web queries) and the corpus has >=5% of its queries ----------
wq=w[(w.corp!='')]
def topc(s):
    vc=s.value_counts(); n=len(s); out=[]
    for i,(c,k) in enumerate(vc.items()):
        if i==0 or (n>=500 and i<3 and k/n>=0.05): out.append(f"{c} ({round(100*k/n)}%)")
        else: break
    return '; '.join(out)
tcs=wq.groupby('country').corp.agg(topc)
cm=pd.read_csv(O+'countries.csv',dtype={'map_id':str}); cm['top_corpora_web']=cm.country.map(tcs).fillna('')
cm.to_csv(O+'countries.csv',index=False)

print(f"  {len(os.listdir('out'))} summary tables written")
