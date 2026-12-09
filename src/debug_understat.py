"""One-off check: save exactly what Understat returns, so the download script can be fixed.

Run from the project folder:
    python src/debug_understat.py
"""

import os

import requests

HEADERS = {"User-Agent": "transfer-value-model/0.1 (github.com/Pratk0310; learning project)"}
os.makedirs("data/raw/understat", exist_ok=True)

page_url = "https://understat.com/league/EPL/2025"
api_url = "https://understat.com/getLeagueData/EPL/2025"

for name, url, extra in [
    ("api", api_url, {"X-Requested-With": "XMLHttpRequest", "Referer": page_url}),
    ("page", page_url, {}),
]:
    response = requests.get(url, headers={**HEADERS, **extra}, timeout=30)
    print(f"{name}: status {response.status_code}, type {response.headers.get('Content-Type')}, "
          f"{len(response.text):,} characters")
    print("   starts with:", response.text[:150].replace("\n", " "))
    with open(f"data/raw/understat/_debug_{name}.txt", "w", encoding="utf-8") as f:
        f.write(response.text)

print("\nSaved both responses in data/raw/understat/")
