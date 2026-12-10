"""Settings for the CLARIN.SI NoSketchEngine log analysis pipeline.

Edit PERIODS to add a reporting period. Everything else normally stays as is.
Paths can be overridden with environment variables (see README.md).
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))

# Folder with access.log-YYYYMMDD.gz files and ske_ip.jsonl (default: the folder above this one)
DATA_DIR = os.environ.get('NSK_DATA_DIR', os.path.abspath(os.path.join(HERE, '..')))
JSONL = os.environ.get('NSK_JSONL', os.path.join(DATA_DIR, 'ske_ip.jsonl'))

# Reporting periods: name -> (first day, last day), both inclusive, local time
PERIODS = {
    '2024-25': ('2024-12-01', '2025-11-30'),
    '2025-26': ('2025-12-01', '2026-11-30'),
}

PERIOD = os.environ.get('NSK_PERIOD', '2025-26')
START, END = PERIODS[PERIOD]

# Reference files shipped with the pipeline
CORPORA_JSON = os.environ.get('NSK_CORPORA_JSON', os.path.join(HERE, 'corpora.json'))  # from fetch_corpora.py
COUNTRY_ISO = os.path.join(HERE, 'country_iso.csv')       # country name -> ISO 3166 numeric (for the map)
WORLD = os.path.join(HERE, 'world_countries.json')         # Natural Earth 1:50m outlines, Crimea in Ukraine
TEMPLATE = os.path.join(HERE, 'template.html')             # stand-alone report page

# Secret used to hash client IPs. Created on first run. Keep it private and do not publish it.
SALT_FILE = os.path.join(HERE, 'salt.txt')

# Output folders
WORK = os.path.join(HERE, 'work', PERIOD)                  # intermediate files (contain IP hashes: keep private)
SITE_ROOT = os.environ.get('NSK_SITE', os.path.join(HERE, 'site'))
SITE = os.path.join(SITE_ROOT, PERIOD)                     # publishable report: index.html + data/

# Show the table of the biggest API clients (user-agent strings) in the published report
SHOW_API_CLIENTS = os.environ.get('NSK_SHOW_API_CLIENTS', '0') == '1'

# Parallel processes for log parsing
WORKERS = int(os.environ.get('NSK_WORKERS', '4'))
