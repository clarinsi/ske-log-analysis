# NoSketchEngine (CLARIN.SI) usage reports

Builds a yearly usage report from the Apache access logs of the CLARIN.SI NoSketchEngine
and the client IP / country file (`ske_ip.jsonl`). Each report is a stand-alone web page
(`site/<period>/index.html` + `data/*.json`) that can be published on GitHub Pages.

## Requirements

- Python 3.9 or newer with **pandas** (`pip install pandas`)
- About 3 GB of free memory for a full year
- The input files in the folder **above** this one (or set `NSK_DATA_DIR`):
  - `access.log-YYYYMMDD.gz` – Apache logs (the file dated D holds the requests of day D-1)
  - `ske_ip.jsonl` – one JSON line per corpus request: `url`, `datetime`, `corpus`, `process`, `h` (client IP), `country`

## Run

```
cd pipeline
python run.py 2025-26          # December 2025 – November 2026
python run.py 2024-25          # December 2024 – November 2025
```

Periods are defined in `config.py` (`PERIODS`); add a line there for a new one.
A full year takes 2–4 minutes. Each run prints the IP match rate, the number of queries
and outages, and lists any days without a log file.

To re-run only part of the pipeline (e.g. after changing the report layout):

```
python run.py 2025-26 --from aggregate     # recompute tables and page
python run.py 2025-26 --only build_site    # page only
```

### Comparison of the three concordancers (landing page)

The landing page also compares ske with skelog and noske. Their logs go in `skelog/` and
`noske/` next to the ske logs (same file names). Run, then rebuild the page:

```
python compare.py                          # 2 minutes; writes work/compare/out/
python run.py 2025-26 --only build_site
```

No client IPs exist for skelog and noske; see the top of `compare.py` for the counting rules
(and why noske's numbers are an upper bound).

Before a new report, refresh the corpus list (types, languages, sizes):
`python fetch_corpora.py`.

## Steps

| Script | What it does | Output (in `work/<period>/`) |
|---|---|---|
| `extract.py` | Reads the raw logs and `ske_ip.jsonl`; matches each corpus request to its client IP and country by timestamp + URL; hashes IPs with a secret salt | `requests.tsv.gz`, `minutes.tsv.gz` |
| `load.py` | Loads the extract into pandas | `req.pkl`, `minutes.pkl` |
| `events.py` | Web vs API vs monitoring; collapses repeated requests into queries | `events.pkl` |
| `qfeat.py` | Query type, length, CQL attributes, follow-up operations | `conc.pkl` |
| `outages.py` | Gaps of 25+ minutes without any run.cgi response | `outages.pkl` |
| `aggregate.py` | All summary tables | `out/*.csv` |
| `build_site.py` | Stand-alone report from `template.html` | `site/<period>/` |

Helpers: `config.py` (settings), `ctype.py` (corpus-type rules – edit them here),
`country_iso.csv` (country name → ISO code for the map), `world_countries.json`
(Natural Earth 1:50m outlines, Crimea as part of Ukraine), `corpora.json` (corpus list).

## Definitions

- **Query**: one request to a tool (concordance, wordlist, collocations, frequency, keywords,
  parallel translate). Identical requests from the same browser and IP for the same corpus
  within 60 s count once (the interface sends each concordance several times). Supporting
  calls (context, document info, corpus info) and monitoring are not counted.
- **Web**: browser user agent with the clarin.si/ske page as referrer. **API**: anything else
  calling run.cgi. Nagios, the “ITP-485 corpus check” and crawlers are excluded.
- **Outage**: no run.cgi response for 25+ minutes; the spring clock change is ignored.
- **Slovenian / other South Slavic**: by the corpus language in the corpus list.

## Publish on GitHub Pages

1. Create a repository (or use an existing one) and copy the contents of `site/` into it
   (or into its `docs/` folder).
2. In the repository: *Settings → Pages → Build and deployment → Deploy from a branch*,
   choose the branch and the folder (`/` or `/docs`).
3. The reports are then at `https://<user>.github.io/<repo>/2025-26/` etc.;
   `site/index.html` links to all periods.

Each `index.html` contains all its data, so it also opens directly from disk (double-click).
The `data/` folders hold the same data as separate JSON files, for reuse; publishing them is optional.

## Privacy

- Only `site/` is meant to be published. It contains aggregated numbers only: no IPs, no queries.
- `work/` contains IP hashes and query texts, and `salt.txt` is the secret used for hashing.
  Keep both private (they are in `.gitignore`).
- The table of the biggest API clients (user-agent strings) is left out of the page by default.
  To include it: `NSK_SHOW_API_CLIENTS=1 python run.py 2025-26 --only build_site`.
