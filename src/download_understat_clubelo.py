"""Download player season stats from Understat.

(Club strength no longer comes from Club Elo's API, which was unreachable in Dec 2026:
we calculate our own Elo in src/club_elo.py. The Club Elo part below is kept as an
optional extra and is allowed to fail.)

Run from the project folder:
    python src/download_understat_clubelo.py

Understat (top 5 leagues only), seasons named by start year (2025 = 2025/26):
    2024 -> 'before' season for the summer 2025 backtest
    2025 -> 'before' season for summer 2026 signings (feeds the fair-value model)
    2026 -> 2026/27 so far (how the signings are doing). Re-run just before publishing.
Club Elo: every club's strength on 14 June 2026 (and 14 June 2025 for the backtest).

Writes:
    data/raw/understat/<league>_<season>.json
    data/raw/clubelo_<date>.csv
"""

import json
import os
import re
import time
from datetime import date

import requests

HEADERS = {"User-Agent": "transfer-value-model/0.1 (github.com/Pratk0310; learning project)"}
LEAGUES = {"GB1": "EPL", "ES1": "La_liga", "IT1": "Serie_A", "L1": "Bundesliga", "FR1": "Ligue_1"}
SEASONS = [2024, 2025, 2026]
ELO_DATES = ["2026-06-14", "2025-06-14"]


def understat_league(league, season, session):
    """Return Understat's league data (players, teams, matches) as a Python dict.

    Understat loads its tables from a JSON endpoint; older versions of the site embedded
    the same data in the page as JSON.parse('...'). Try the endpoint first, then the page.
    """
    page_url = f"https://understat.com/league/{league}/{season}"
    api_url = f"https://understat.com/getLeagueData/{league}/{season}"

    response = session.get(api_url, headers={**HEADERS, "X-Requested-With": "XMLHttpRequest",
                                             "Referer": page_url}, timeout=30)
    if response.ok:
        try:
            data = response.json()
            if "players" in data:
                return data
        except ValueError:
            pass

    # fallback: data embedded in the HTML page
    response = session.get(page_url, headers=HEADERS, timeout=30)
    response.raise_for_status()
    match = re.search(r"playersData\s*=\s*JSON\.parse\('(.*?)'\)", response.text)
    if not match:
        raise RuntimeError(f"No player data found for {league} {season}")
    players = json.loads(match.group(1).encode("utf-8").decode("unicode_escape"))
    return {"players": players}


def main():
    os.makedirs("data/raw/understat", exist_ok=True)
    session = requests.Session()

    for code, league in LEAGUES.items():
        for season in SEASONS:
            try:
                data = understat_league(league, season, session)
                with open(f"data/raw/understat/{code}_{season}.json", "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False)
                print(f"Understat {league:<10} {season}/{str(season + 1)[2:]}: {len(data['players']):>4} players")
            except Exception as error:   # keep going; report at the end
                print(f"Understat {league:<10} {season}: FAILED ({error})")
            time.sleep(2)   # be polite

    for day in ELO_DATES:
        try:
            response = requests.get(f"http://api.clubelo.com/{day}", headers=HEADERS, timeout=30)
            response.raise_for_status()
            with open(f"data/raw/clubelo_{day}.csv", "w", encoding="utf-8") as f:
                f.write(response.text)
            print(f"Club Elo {day}: {response.text.count(chr(10)) - 1} clubs")
        except Exception as error:
            print(f"Club Elo {day}: FAILED ({error})")
        time.sleep(1)

    with open("data/raw/understat/_downloaded_on.txt", "w") as f:
        f.write(date.today().isoformat())   # remember when the 2026/27 numbers were taken


if __name__ == "__main__":
    main()
