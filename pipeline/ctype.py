"""Corpus metadata (from corpora.json) and the corpus-type rules."""
import json, re, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as CFG
C=json.load(open(CFG.CORPORA_JSON, encoding="utf-8"))["data"]
META={c['corpname']:c for c in C}
RULES=[
 ('Parallel', r'^spook'),
 ('Parliamentary', r'^(parlamint|siparl|yu1parl|kranjska|parlaspeech)'),
 ('Manually annotated', r'^(suk\d|ssj500k|hr500k|setimes|jos1m|janes_(tag|norm|syn|kratko|vejica|preklop)|reldi_|raput|goo300k|rsdo5|kapelski|zrc16)'),
 ('Social media', r'^(janes|tweet_|scsms)'),
 ('Web', r'(wac|^classlaweb|^pdrs|^jpwac)'),
 ('Wikipedia', r'^classlawiki'),
 ('Reference', r'^(gfida|kres|fidaplus|mfida|enc_|riznica)'),
 ('News / monitor', r'^(trendi|engri)'),
 ('Spoken', r'^(gos|rogdialog|asck|torlak|mojezik|maptask)'),
 ('Historical & literary', r'^(imp$|k16|speriodika|siius|eltec|prilit|cvet|kdsp|maj68)'),
 ('Learner & school', r'^(solar|kost|cckuus|sbsj|maks)'),
 ('Academic', r'^(oss\d|kas|kzb|jezkor|dsi$)'),
]
def ctype(c):
    for t,r in RULES:
        if re.search(r,c): return t
    m=META.get(c)
    if m and m.get('aligned'): return 'Parallel'
    if m is None: return 'Unknown (not listed)'
    return 'Specialised'
def family(c):
    # strip version-ish suffixes to group versions
    return re.sub(r'(\d+|_dedup)$','',c)
