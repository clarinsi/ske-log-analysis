"""Step 4: query type, CQL attributes, operations, length for every concordance query (conc.pkl)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as CFG
os.chdir(CFG.WORK)
import pandas as pd, json, re
ev=pd.read_pickle('events.pkl')
c=ev[ev.tool=='Concordance'].copy()
SEL={'iqueryrow':'Simple','cqlrow':'CQL','lemmarow':'Lemma','phraserow':'Phrase','wordrow':'Word form','charrow':'Character','cqlrowrow':'CQL'}
OPN={'r':'Random sample','e':'Shuffle','E':'Shuffle','f':'First hit per document','F':'First hit per document','D':'Remove duplicates','g':'Group/sort','L':'Line group'}
ATTR=re.compile(r"\b([a-z_]+)\s*!?=\s*\"?",re.I)
def cqlfeat(s):
    toks=len(re.findall(r'\[[^\]]*\]',s))
    attrs=sorted(set(a.lower() for a in ATTR.findall(s)))
    rx=bool(re.search(r'="[^"]*(\.\*|\.\+|\||\[|\\|\?|\{)',s))
    within=bool(re.search(r'within|containing|<[a-z]',s))
    glob=bool(re.search(r'\d:[a-z]|&\s*\d',s))
    return toks,attrs,rx,within,glob
rows=[]
for r in c.itertuples():
    sel='?'; text=''; ops=[]; filt=[]
    if r.js:
        try: j=json.loads(r.js); cq=j.get('concordance_query',[])
        except Exception: cq=[]
        if isinstance(cq,dict): cq=[cq]
        if cq:
            f=cq[0]; sel=SEL.get(f.get('queryselector',''),'Other')
            text=f.get('cql') or f.get('iquery') or f.get('lemma') or f.get('phrase') or f.get('word') or f.get('char') or ''
            for o in cq[1:]:
                if 'q' in o and o['q']: ops.append(OPN.get(o['q'][0],'Other op'))
                elif 'pnfilter' in o: ops.append('Positive filter' if o['pnfilter']=='p' else 'Negative filter')
                elif 'mlsort_options' in o: ops.append('Sort')
                else: ops.append('Other op')
    elif r.q:
        qq=r.q
        if qq.startswith('q'): sel='CQL'; text=qq[1:]
        else: sel='Other'; text=qq
    else:
        o=json.loads(r.other)
        if 'iquery' in o: sel='Simple'; text=o['iquery']
        elif 'cql' in o: sel='CQL'; text=o['cql']
        elif 'lemma' in o: sel='Lemma'; text=o['lemma']
        elif 'word' in o: sel='Word form'; text=o['word']
        elif 'phrase' in o: sel='Phrase'; text=o['phrase']
    if sel=='CQL':
        toks,attrs,rx,within,glob=cqlfeat(text)
    else:
        toks=len(text.split()); attrs=[]; rx=bool(re.search(r'[*?|]',text)); within=False; glob=False
    rows.append((r.Index,sel,text[:300],toks,'|'.join(attrs),rx,within,glob,'|'.join(ops),len(ops)>0))
f=pd.DataFrame(rows,columns=['i','qtype','qtext','ntok','attrs','regex','within','glob','ops','has_ops']).set_index('i')
c=c.join(f); c.to_pickle('conc.pkl')
