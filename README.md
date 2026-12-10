# CLARIN.SI NoSketchEngine – usage reports

Yearly usage reports for the [CLARIN.SI NoSketchEngine](https://www.clarin.si/ske/) concordancer,
built from its Apache access logs and a client IP / country file.

**Reports:** https://clarinsi.github.io/ske-log-analysis/

| Period | Report |
|---|---|
| December 2025 – November 2026 | [2025-26/](https://clarinsi.github.io/ske-log-analysis/2025-26/) |
| December 2024 – November 2025 | [2024-25/](https://clarinsi.github.io/ske-log-analysis/2024-25/) |

Each report shows queries per day and month, the most queried corpora, corpus types and languages,
query types (simple, CQL, lemma …), when the service is used, where users come from, and detected outages.
The reports contain aggregated numbers only.

Each `index.html` is self-contained (data included); it only loads the d3 charting library from jsDelivr.

## Pipeline

The [`pipeline/`](pipeline/) folder holds the scripts that produce the reports. See
[`pipeline/README.md`](pipeline/README.md) for requirements, how to run it for a new period,
and how the numbers are defined. The raw logs and IP data are not part of this repository.

To add a new year: run `python run.py <period>` in `pipeline/`, then copy
`pipeline/site/<period>/index.html`, `pipeline/site/index.html` and `pipeline/site/clarinsi-logo.png` into the root of this repository.
