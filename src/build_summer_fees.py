"""Build one clean table of summer 2026 signings by top 5 league clubs, with fees.

Run from the project folder (after src/download_club_pages.py):
    python src/build_summer_fees.py

Sources (all already saved in data/raw/):
  1. Wikipedia 'List of English football transfers summer 2026'  -> Premier League buyers (fees in £)
  2. Wikipedia 2026-27 club season pages                           -> La Liga, Serie A, Bundesliga, Ligue 1 buyers
  3. Wikipedia 'List of Italian football transfers summer 2026'   -> fills gaps for Serie A buyers
  4. Open Transfermarkt dataset (DuckDB)                            -> player_id link, cross-check, last-resort fee

Writes:
  data/processed/summer_2026_signings.parquet   one row per signing (player + buying club)
  data/processed/summer_2026_signings.csv       same, easy to open in Excel
  data/processed/summer_2026_coverage.csv       per-club coverage report
"""

import difflib
import os
import sys

import duckdb
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from wiki_fees import match_club_name, normalise_name, read_club_page, read_country_list   # noqa: E402

WINDOW_START = "2026-02-03"    # day after the winter 2026 window closed
WINDOW_END = "2026-09-05"      # deadline day was 1 Sep; a few deals were announced 2-3 Sep
SNAPSHOT_DATE = "2026-06-14"
TOP5 = ("GB1", "ES1", "IT1", "L1", "FR1")

# club names that differ between Wikipedia pages
ALIASES = {"Milan": "AC Milan", "Inter": "Inter Milan", "Strasborug": "Strasbourg"}

# where a club's fee is best documented (lower number = more trusted)
SOURCE_RANK_PL = {"wiki_england_list": 1, "wiki_italy_list": 2, "wiki_club_page": 3, "transfermarkt_dataset": 4}
SOURCE_RANK_OTHER = {"wiki_club_page": 1, "wiki_england_list": 2, "wiki_italy_list": 3, "transfermarkt_dataset": 4}


def load_wikipedia(clubs):
    """All incoming moves to top 5 clubs from the three Wikipedia sources, in one table."""
    top5_clubs = set(clubs["club"])
    frames = []

    for source, path in [("wiki_england_list", "data/raw/wiki_england_summer_2026.html"),
                         ("wiki_italy_list", "data/raw/wiki_transfers_italy.html")]:
        df = read_country_list(path)
        df["buyer"] = df["buyer"].replace(ALIASES)
        df = df[df["buyer"].isin(top5_clubs)].copy()
        df["source"] = source
        frames.append(df)

    pages_found = []
    for _, club in clubs[clubs["league"] != "GB1"].iterrows():
        path = f"data/raw/club_pages/{club['league']}_{club['article']}.html"
        if not os.path.exists(path):
            continue
        df = read_club_page(path, club["club"])
        df["source"] = "wiki_club_page"
        frames.append(df)
        pages_found.append(club["club"])

    wiki = pd.concat(frames, ignore_index=True)
    wiki = wiki.merge(clubs[["club", "league"]], left_on="buyer", right_on="club", how="left").drop(columns="club")
    return wiki, set(pages_found)


def load_transfermarkt(con):
    """Summer 2026 moves into top 5 clubs recorded in the open dataset (it stops in early July)."""
    return con.sql(f"""
        SELECT t.player_id, t.player_name AS player, t.from_club_name AS seller,
               t.to_club_name AS tm_buyer, c.domestic_competition_id AS league,
               t.transfer_date AS date, t.transfer_fee / 1e6 AS fee_base_eur_m,
               t.market_value_in_eur / 1e6 AS tm_value_eur_m
        FROM transfers AS t
        JOIN clubs AS c ON CAST(t.to_club_id AS VARCHAR) = c.club_id
        WHERE c.domestic_competition_id IN {TOP5}
          AND t.transfer_date BETWEEN '{WINDOW_START}' AND '{WINDOW_END}'
    """).df()


# well-known players whose Wikipedia name differs from their Transfermarkt name
NAME_ALIASES = {"savio": "savinho"}


def club_tokens(name):
    """Distinctive words of a club name: 'Paris Saint-Germain FC' -> {'paris', 'saint', 'germain'}."""
    return {t for t in normalise_name(name).replace("-", " ").split() if len(t) >= 3 and t not in {"club", "fc"}}


def link_player_ids(signings, tm_moves, con):
    """Attach Transfermarkt player_id to each signing, so it can be joined to the player snapshot.

    Tried in order, stopping at the first that gives exactly one player:
      1. same move recorded in the open dataset (name + buying league)
      2. exact name, where the player's club before the window matches the seller (or is the only one)
      3. same words in a different order ('Lee Kang-in' = 'Kang-in Lee')
      4. surname + first initial + matching club ('Andy Robertson' = 'Andrew Robertson' at Liverpool)
    A name match whose club doesn't fit and whose valuation is over a year old is rejected
    (e.g. Wikipedia's 'Sávio' at Man City is not the Sávio at Rio Ave valued in 2024).
    """
    players = con.sql(f"""
        WITH latest AS (
            SELECT player_id, current_club_name, date,
                   ROW_NUMBER() OVER (PARTITION BY player_id ORDER BY date DESC) AS rn
            FROM player_valuations WHERE date <= '{SNAPSHOT_DATE}'
        )
        SELECT p.player_id, p.name, l.current_club_name AS club_before, l.date AS last_value_date
        FROM players p LEFT JOIN latest l ON p.player_id = l.player_id AND l.rn = 1
    """).df()
    players["name_key"] = players["name"].map(normalise_name)
    players["sorted_key"] = players["name_key"].map(lambda n: " ".join(sorted(n.replace("-", " ").split())))
    players["initial_key"] = players["name_key"].map(
        lambda n: f"{n.split()[0][0]} {n.split()[-1]}" if len(n.split()) >= 2 else n)
    players["club_tok"] = players["club_before"].map(club_tokens)
    players["recent"] = players["last_value_date"] >= pd.Timestamp(SNAPSHOT_DATE) - pd.Timedelta(days=365)

    tm = tm_moves.assign(name_key=tm_moves["player"].map(normalise_name)).drop_duplicates(["name_key", "league"])
    out = signings.copy()
    out["name_key"] = out["name_key"].replace(NAME_ALIASES)
    out = out.merge(tm[["name_key", "league", "player_id"]], on=["name_key", "league"], how="left")
    out["match_method"] = out["player_id"].notna().map({True: "same_move_in_dataset", False: None})

    def pick(candidates, seller_tok, require_club):
        """Choose one candidate: prefer the one whose club fits the seller."""
        if candidates.empty:
            return None
        fits = candidates[candidates["club_tok"].map(lambda c: bool(c & seller_tok))]
        if len(fits) == 1:
            return fits["player_id"].iloc[0]
        if require_club or len(candidates) != 1:
            return None
        only = candidates.iloc[0]
        return only["player_id"] if only["recent"] else None   # lone name match must be an active player

    for i in out.index[out["player_id"].isna()]:
        key = out.at[i, "name_key"]
        seller_tok = club_tokens(out.at[i, "seller"])
        words = key.replace("-", " ").split()
        steps = [
            ("exact_name", players[players["name_key"] == key], False),
            ("reordered_name", players[players["sorted_key"] == " ".join(sorted(words))], False),
            ("initial_surname_club", players[players["initial_key"] == (f"{words[0][0]} {words[-1]}" if len(words) >= 2 else key)], True),
        ]
        for method, candidates, require_club in steps:
            pid = pick(candidates, seller_tok, require_club)
            if pid is not None:
                out.at[i, "player_id"] = pid
                out.at[i, "match_method"] = method
                break

    out["player_id"] = out["player_id"].astype("Int64")
    return out


def main():
    clubs = pd.read_csv("data/processed/clubs_wiki.csv")
    con = duckdb.connect("data/raw/transfermarkt-datasets.duckdb", read_only=True)

    wiki, pages_found = load_wikipedia(clubs)
    wiki = wiki[wiki["date"].between(WINDOW_START, WINDOW_END) | wiki["date"].isna()]
    wiki = wiki[wiki["kind"] != "loan_return"].copy()

    tm_moves = load_transfermarkt(con)
    # only PAID moves from the dataset become rows: its fee-0 rows mix free transfers,
    # loans and loan returns with no way to tell them apart
    tm_rows = tm_moves[tm_moves["fee_base_eur_m"] > 0].assign(
        source="transfermarkt_dataset", kind="permanent", fee_raw="")
    tm_rows["fee_total_eur_m"] = tm_rows["fee_base_eur_m"]

    # every row gets a matching key: normalised player name + buying league
    # (league, not club name: the open dataset spells clubs differently, e.g. 'Man Utd')
    wiki["name_key"] = wiki["player"].map(normalise_name)
    tm_rows["name_key"] = tm_rows["player"].map(normalise_name)
    # attach the Wikipedia buyer to dataset rows where the same player/league appears on Wikipedia;
    # otherwise match the dataset's club name to one of the 96 clubs of 2026-27. The dataset files
    # clubs under their last tracked league, so relegated clubs (Wolves, Pisa, Stoke...) are dropped here.
    buyer_lookup = wiki.drop_duplicates(["name_key", "league"]).set_index(["name_key", "league"])["buyer"]
    clubs_by_league = clubs.groupby("league")["club"].apply(list)
    tm_rows["buyer"] = [
        buyer_lookup.get((k, lg)) or match_club_name(b, clubs_by_league.get(lg, []))
        for k, lg, b in zip(tm_rows["name_key"], tm_rows["league"], tm_rows["tm_buyer"])
    ]
    dropped = tm_rows[tm_rows["buyer"].isna()]
    if len(dropped):
        print("Dataset moves dropped (buyer not in a 2026-27 top 5 league):",
              ", ".join(sorted(set(dropped["tm_buyer"]))))
    tm_rows = tm_rows[tm_rows["buyer"].notna()].copy()

    cols = ["player", "name_key", "seller", "buyer", "league", "date", "kind",
            "fee_base_eur_m", "fee_total_eur_m", "fee_raw", "source"]
    allrows = pd.concat([wiki[cols], tm_rows[cols]], ignore_index=True)

    # same buyer + nearly the same name = same signing, spelled differently ('Satpaev' / 'Satpayev')
    canonical = {}
    for buyer, group in allrows.groupby("buyer"):
        seen = []
        for key in group["name_key"].unique():
            close = difflib.get_close_matches(key, seen, n=1, cutoff=0.88)
            canonical[(buyer, key)] = close[0] if close else key
            if not close:
                seen.append(key)
    allrows["name_key"] = [canonical[(b, k)] for b, k in zip(allrows["buyer"], allrows["name_key"])]

    # cross-check: how far apart are the fees when two sources report the same deal?
    disclosed = allrows[allrows["fee_base_eur_m"] > 0]
    spread = disclosed.groupby(["name_key", "league"])["fee_base_eur_m"].agg(["min", "max", "count"])
    spread = spread[spread["count"] > 1]

    # pick the most trusted row per signing: a disclosed fee first, then by source rank
    allrows["has_fee"] = allrows["fee_base_eur_m"].notna()
    allrows["rank"] = [
        (SOURCE_RANK_PL if lg == "GB1" else SOURCE_RANK_OTHER)[src]
        for lg, src in zip(allrows["league"], allrows["source"])
    ]
    allrows["n_sources"] = allrows.groupby(["name_key", "league"])["source"].transform("nunique")
    best = (allrows.sort_values(["has_fee", "rank"], ascending=[False, True])
                   .drop_duplicates(["name_key", "league"])
                   .copy())

    best = best.merge(spread.rename(columns={"min": "fee_min_any_source", "max": "fee_max_any_source"})
                            [["fee_min_any_source", "fee_max_any_source"]],
                      left_on=["name_key", "league"], right_index=True, how="left")

    best = link_player_ids(best, tm_moves, con)
    best["fee_status"] = best["kind"].map({
        "permanent": "disclosed", "free": "free", "loan": "loan", "undisclosed": "undisclosed"})
    best.loc[(best["kind"] == "permanent") & best["fee_base_eur_m"].isna(), "fee_status"] = "undisclosed"

    best = best.sort_values("fee_base_eur_m", ascending=False, na_position="last")
    keep = ["player", "player_id", "match_method", "buyer", "league", "seller", "date", "fee_status",
            "fee_base_eur_m", "fee_total_eur_m", "fee_raw", "source", "n_sources",
            "fee_min_any_source", "fee_max_any_source"]
    best[keep].to_parquet("data/processed/summer_2026_signings.parquet", index=False)
    best[keep].to_csv("data/processed/summer_2026_signings.csv", index=False)

    # coverage per club: did we have a page, and how many disclosed fees?
    paid = best[best["fee_status"] == "disclosed"].groupby("buyer").size().rename("disclosed_fees")
    allsign = best.groupby("buyer").size().rename("signings")
    coverage = clubs[["league", "club"]].merge(allsign, left_on="club", right_index=True, how="left") \
                                        .merge(paid, left_on="club", right_index=True, how="left")
    coverage["club_page"] = coverage.apply(
        lambda r: "england_list" if r["league"] == "GB1" else ("yes" if r["club"] in pages_found else "missing"), axis=1)
    coverage = coverage.fillna({"signings": 0, "disclosed_fees": 0})
    coverage.to_csv("data/processed/summer_2026_coverage.csv", index=False)

    # ---- summary printed for the log ----
    print("Signings by top 5 clubs:", len(best))
    print(best.groupby(["league", "fee_status"]).size().unstack(fill_value=0))
    print("\nDisclosed-fee spending by league (EUR m, base fee):")
    print(best[best["fee_status"] == "disclosed"].groupby("league")["fee_base_eur_m"].agg(["count", "sum"]).round(1))
    print("\nplayer_id linked:", best["player_id"].notna().sum(), "of", len(best),
          best["match_method"].value_counts(dropna=False).to_dict())
    print("Deals reported by 2+ sources with a fee:", len(spread),
          "| median gap between sources: {:.1f}%".format(
              ((spread["max"] - spread["min"]) / spread["max"] * 100).median() if len(spread) else 0))
    print("Club pages missing:", ", ".join(coverage.loc[coverage["club_page"] == "missing", "club"]))


if __name__ == "__main__":
    main()
