"""Download the current corpus list (names, languages, sizes) from the CLARIN.SI NoSketchEngine to corpora.json.

Run it before a new report if corpora were added or renamed. The reports use it for corpus types and languages.
"""
import os, json, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
URL = 'https://www.clarin.si/ske/bonito/run.cgi/corpora'
with urllib.request.urlopen(URL, timeout=60) as r:
    data = json.load(r)
json.dump(data, open(os.path.join(HERE, 'corpora.json'), 'w', encoding='utf-8'), ensure_ascii=False)
print(f"{len(data['data'])} corpora saved to corpora.json")
