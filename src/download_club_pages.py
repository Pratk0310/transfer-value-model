"""Download the 2026-27 Wikipedia season page of every La Liga, Serie A,
Bundesliga and Ligue 1 club, for their summer 2026 transfer fees.

Run from the project folder:
    python src/download_club_pages.py

Reads:  data/raw/wiki_season_<league>.html  (league season pages, already downloaded)
Writes: data/raw/club_pages/<league>_<article>.html
        data/processed/clubs_wiki.csv  (club name, league, Wikipedia article)
"""

import os
import time
from io import StringIO
from urllib.parse import unquote

import pandas as pd
import requests

HEADERS = {"User-Agent": "transfer-value-model/0.1 (github.com/Pratk0310; learning project)"}
LEAGUES = ["GB1", "ES1", "IT1", "L1", "FR1"]


def club_list():
    """Read the club table of each league's season page, with each club's article link."""
    rows = []
    for league in LEAGUES:
        with open(f"data/raw/wiki_season_{league}.html", encoding="utf-8") as f:
            html = f.read()
        table = pd.read_html(StringIO(html), match="Stadium", extract_links="body")[0]
        for cell in table.iloc[:, 0]:
            if not isinstance(cell, tuple) or cell[1] is None:
                continue
            club_name, link = cell
            article = unquote(link.split("/wiki/")[-1])
            rows.append({"league": league, "club": club_name, "article": article})
    clubs = pd.DataFrame(rows)
    clubs["season_page"] = "2026–27_" + clubs["article"] + "_season"
    return clubs


def main():
    clubs = club_list()
    os.makedirs("data/processed", exist_ok=True)
    clubs.to_csv("data/processed/clubs_wiki.csv", index=False)
    print("Clubs per league:", clubs["league"].value_counts().to_dict())

    os.makedirs("data/raw/club_pages", exist_ok=True)
    to_download = clubs[clubs["league"] != "GB1"]   # Premier League fees come from the England list
    failed = []

    for i, (_, row) in enumerate(to_download.iterrows(), start=1):
        url = "https://en.wikipedia.org/wiki/" + row["season_page"]
        try:
            response = requests.get(url, headers=HEADERS, timeout=30)
            response.raise_for_status()
            path = f"data/raw/club_pages/{row['league']}_{row['article']}.html"
            with open(path, "w", encoding="utf-8") as f:
                f.write(response.text)
            print(f"[{i}/{len(to_download)}] ok      {row['club']}")
        except requests.RequestException as error:
            failed.append(row["club"])
            print(f"[{i}/{len(to_download)}] FAILED  {row['club']}  ({error.__class__.__name__})")
        time.sleep(1)   # be polite to Wikipedia

    print(f"\nDone: {len(to_download) - len(failed)} downloaded, {len(failed)} failed")
    if failed:
        print("No page found for:", ", ".join(failed))


if __name__ == "__main__":
    main()
