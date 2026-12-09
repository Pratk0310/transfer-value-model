"""Club strength for the model: our Elo ratings on the snapshot dates, checked against Club Elo.

Run from the project folder:
    python src/build_club_strength.py

Reads:  data/raw/transfermarkt-datasets.duckdb      (match results, clubs)
        data/processed/clubs_wiki.csv               (the 96 top 5 clubs of 2026-27, Wikipedia names)
        data/raw/clubelo_archive_extract.csv            (Club Elo ratings archived on GitHub, for checking)
Writes: data/processed/club_elo.parquet            every club's Elo on 14 Jun 2026 and 14 Jun 2025
        data/processed/top5_clubs_2026_27.csv       the 96 clubs with dataset club_id and Elo
        data/processed/summer_2026_signings.parquet updated with buyer and seller Elo
"""

import difflib
import os
import sys

import duckdb
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from club_elo import compute_elo, load_games, ratings_on   # noqa: E402
from wiki_fees import normalise_name                       # noqa: E402

DB = "data/raw/transfermarkt-datasets.duckdb"
SNAPSHOTS = ["2026-06-14", "2025-06-14"]
CHECK_DATES = ["2024-06-14", "2025-06-14", "2026-01-14"]
COUNTRY = {"GB1": "ENG", "ES1": "ESP", "IT1": "ITA", "L1": "GER", "FR1": "FRA",
           "PO1": "POR", "NL1": "NED", "TR1": "TUR", "BE1": "BEL"}
STOPWORDS = {"fc", "cf", "ac", "as", "sc", "club", "de", "calcio", "football", "futbol", "sv", "vfl", "vfb",
             "tsg", "rc", "ssc", "ss", "afc", "ud", "ca", "cd", "rcd", "sd", "sl", "ogc", "stade", "olympique",
             "spa", "s", "fsv", "bsc", "balompie", "1846", "1899", "1907", "1909", "1913", "04", "05", "07", "29"}

# Wikipedia name -> dataset name, where automatic matching can't tell
MANUAL = {"Barcelona": "FC Barcelona", "Espanyol": "RCD Espanyol Barcelona", "Inter Milan": "Inter Milan",
          "AC Milan": "AC Milan", "Roma": "Associazione Sportiva Roma", "Lazio": "Società Sportiva Lazio S.p.A.",
          "Lyon": "Olympique Lyon", "Marseille": "Olympique Marseille", "Paris Saint-Germain": "Paris Saint-Germain",
          "Paris FC": "Paris FC", "Real Madrid": "Real Madrid", "Real Betis": "Real Betis Balompié",
          "Real Sociedad": "Real Sociedad", "Atlético Madrid": "Atlético de Madrid", "Brest": "Stade Brestois 29",
          "Rennes": "Stade Rennais FC", "Toulouse": "FC Toulouse", "Nice": "OGC Nice", "Lille": "LOSC Lille",
          "Bayern Munich": "Bayern Munich", "Bayer Leverkusen": "Bayer 04 Leverkusen", "Celta Vigo": "Celta de Vigo",
          "Deportivo La Coruña": "Deportivo de La Coruña", "Deportivo A Coruña": "Deportivo de La Coruña"}


def tokens(name):
    return {t for t in normalise_name(name).replace("-", " ").split() if t not in STOPWORDS and len(t) > 1}


def similarity(a, b):
    ta, tb = tokens(a), tokens(b)
    overlap = len(ta & tb) / max(1, len(ta | tb))
    return overlap + 0.5 * difflib.SequenceMatcher(None, normalise_name(a), normalise_name(b)).ratio()


def best_match(name, candidates):
    scored = sorted(((similarity(name, c), c) for c in candidates), reverse=True)
    return scored[0] if scored else (0, None)


def check_against_clubelo(history, clubs):
    """Correlation between our ratings and Club Elo's on the check dates (clubs in 9 leagues)."""
    archive = pd.read_csv("data/raw/clubelo_archive_extract.csv")
    results = []
    for day in CHECK_DATES:
        ref = archive[archive["date"] == day]
        rows = []
        for league, country in COUNTRY.items():
            for _, club in clubs[clubs["domestic_competition_id"] == league].iterrows():
                score, match = best_match(club["name"], ref.loc[ref["Country"] == country, "Club"])
                if score >= 0.6:
                    rows.append((club["club_id"], match, score))
        pairs = (pd.DataFrame(rows, columns=["club_id", "Club", "score"])
                   .sort_values("score", ascending=False).drop_duplicates("Club")
                   .merge(ref[["Club", "Elo"]], on="Club")
                   .merge(ratings_on(history, day).rename("ours"), left_on="club_id", right_index=True))
        results.append((day, len(pairs), round(pairs["Elo"].corr(pairs["ours"]), 3)))
    return results


def main():
    con = duckdb.connect(DB, read_only=True)
    clubs = con.sql("SELECT CAST(club_id AS INTEGER) AS club_id, name, domestic_competition_id FROM clubs").df()

    games = load_games(DB, until=SNAPSHOTS[0])
    _, history = compute_elo(games)
    print(f"Elo computed from {len(games):,} games")

    for day, n, corr in check_against_clubelo(history, clubs):
        print(f"Check vs Club Elo on {day}: {n} clubs, correlation {corr}")

    elo = pd.concat([ratings_on(history, d) for d in SNAPSHOTS], axis=1).reset_index()
    elo = elo.merge(clubs, on="club_id", how="left")
    elo.to_parquet("data/processed/club_elo.parquet", index=False)

    # --- the 96 top 5 clubs of 2026-27: Wikipedia name -> dataset club_id -> Elo ---
    wiki = pd.read_csv("data/processed/clubs_wiki.csv")
    rows = []
    for _, club in wiki.iterrows():
        pool = clubs[clubs["domestic_competition_id"] == club["league"]]
        if club["club"] in MANUAL and MANUAL[club["club"]] in set(pool["name"]):
            match, score = MANUAL[club["club"]], 9.0
        else:
            score, match = best_match(club["club"], pool["name"])
        ok = score >= 0.75
        club_id = pool.loc[pool["name"] == match, "club_id"].iloc[0] if ok else None
        rows.append({**club.to_dict(), "dataset_name": match if ok else None, "club_id": club_id,
                     "match_score": round(score, 2)})
    top5 = pd.DataFrame(rows).merge(elo[["club_id", "elo_2026-06-14"]], on="club_id", how="left")

    # Promoted clubs: either never tracked by the dataset (no rating at all), or tracked years ago
    # and promoted back (rating frozen at relegation, e.g. Troyes 2023, Malaga 2018). Both get the
    # 20th percentile of their new league, the same rule the Elo uses for newcomers.
    # last LEAGUE or European game: relegated clubs still play cup games, which don't count here
    main_games = games[games["competition_type"] != "domestic_cup"]
    last_game = pd.concat([main_games[["date", "home_club_id"]].rename(columns={"home_club_id": "club_id"}),
                           main_games[["date", "away_club_id"]].rename(columns={"away_club_id": "club_id"})]
                          ).groupby("club_id")["date"].max()
    stale = top5["club_id"].map(last_game) < pd.Timestamp(SNAPSHOTS[0]) - pd.Timedelta(days=300)
    top5.loc[stale, "elo_2026-06-14"] = None
    league_p20 = top5.groupby("league")["elo_2026-06-14"].quantile(0.2)
    top5["elo_imputed"] = top5["elo_2026-06-14"].isna()
    top5["elo_2026-06-14"] = top5["elo_2026-06-14"].fillna(top5["league"].map(league_p20))
    top5.to_csv("data/processed/top5_clubs_2026_27.csv", index=False)

    print("\nTop 5 league clubs matched to the dataset:", top5["club_id"].notna().sum(), "of", len(top5))
    print("Elo set to league 20th percentile (promoted, no recent games):",
          ", ".join(top5.loc[top5["elo_imputed"], "club"]))
    print("\nStrongest clubs on 14 June 2026 (our Elo):")
    print(top5.sort_values("elo_2026-06-14", ascending=False).head(10)[["club", "league", "elo_2026-06-14"]]
              .round(0).to_string(index=False))

    # --- add buyer and seller strength to the signings ---
    signings = pd.read_parquet("data/processed/summer_2026_signings.parquet")
    signings = signings.drop(columns=[c for c in signings.columns if c in ("buyer_elo", "seller_club_id", "seller_elo")])
    signings["buyer_elo"] = signings["buyer"].map(dict(zip(top5["club"], top5["elo_2026-06-14"])))
    seller = con.sql("""
        WITH latest AS (
            SELECT player_id, current_club_id,
                   ROW_NUMBER() OVER (PARTITION BY player_id ORDER BY date DESC) AS rn
            FROM player_valuations WHERE date <= '2026-06-14'
        )
        SELECT player_id, current_club_id AS seller_club_id FROM latest WHERE rn = 1
    """).df()
    signings = signings.merge(seller, on="player_id", how="left")
    signings = signings.merge(elo[["club_id", "elo_2026-06-14"]].rename(
        columns={"club_id": "seller_club_id", "elo_2026-06-14": "seller_elo"}), on="seller_club_id", how="left")
    signings.to_parquet("data/processed/summer_2026_signings.parquet", index=False)
    signings.to_csv("data/processed/summer_2026_signings.csv", index=False)
    print(f"\nSignings with buyer Elo: {signings['buyer_elo'].notna().sum()} of {len(signings)}; "
          f"with seller Elo: {signings['seller_elo'].notna().sum()}")


if __name__ == "__main__":
    main()
