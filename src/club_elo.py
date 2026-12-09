"""Our own Elo ratings for every club, calculated from match results in the open dataset.

Why: Club Elo's data service was unreachable (Dec 2026), and building the ratings ourselves
makes every number traceable. They are checked against Club Elo's published ratings
(archived on GitHub up to January 2026) in src/build_club_strength.py.

How Elo works, in one paragraph:
Every club has a rating. Before each match we compute the expected result from the rating gap
(home side gets a bonus). After the match, ratings move by K x (actual - expected): a win
that was expected moves little, an upset moves a lot. Bigger winning margins move ratings more.
European competitions link the leagues together, so a rating means the same thing everywhere.
"""

import duckdb
import numpy as np
import pandas as pd

K = 30                 # how fast ratings react to results (tuned against Club Elo)
HOME_ADVANTAGE = 50    # rating points added to the home side's strength (tuned)
START_RATING = 1500    # rating for clubs in their first season of the data (2012)
COMPETITIONS = ("domestic_league", "international_cup", "domestic_cup")
CUP_WEIGHT = 0.5       # domestic cup games count half (rotated squads, lower stakes)
EUROPE_WEIGHT = 4.0    # European games count more: they are what links one league's ratings to another's (tuned)
RETURN_GAP_DAYS = 300  # a club back after this long (e.g. promoted again) is re-rated like a newcomer


def load_games(db_path, until):
    con = duckdb.connect(db_path, read_only=True)
    games = con.sql(f"""
        SELECT date, competition_id, competition_type,
               home_club_id, away_club_id, home_club_goals AS hg, away_club_goals AS ag
        FROM games
        WHERE competition_type IN {COMPETITIONS}
          AND date <= '{until}'
          AND home_club_goals IS NOT NULL AND away_club_goals IS NOT NULL
        ORDER BY date, game_id
    """).df()
    con.close()
    return games


def margin_multiplier(goal_diff):
    """Bigger wins move ratings more (World Football Elo formula)."""
    goal_diff = abs(goal_diff)
    if goal_diff <= 1:
        return 1.0
    if goal_diff == 2:
        return 1.5
    return (11 + goal_diff) / 8


def compute_elo(games, k=K, home_advantage=HOME_ADVANTAGE, europe_weight=EUROPE_WEIGHT):
    """Run through all games in date order. Returns final ratings and the full rating history."""
    ratings = {}
    league_of = {}          # each club's most recent league, to rate newcomers sensibly
    last_seen = {}          # date of each club's previous game
    history = []

    for g in games.itertuples(index=False):
        today = pd.Timestamp(g.date)
        for club in (g.home_club_id, g.away_club_id):
            away_too_long = club in last_seen and (today - last_seen[club]).days > RETURN_GAP_DAYS
            if club not in ratings or (away_too_long and g.competition_type == "domestic_league"):
                ratings[club] = newcomer_rating(club, g, ratings, league_of)
            last_seen[club] = today
        if g.competition_type == "domestic_league":
            league_of[g.home_club_id] = g.competition_id
            league_of[g.away_club_id] = g.competition_id

        r_home, r_away = ratings[g.home_club_id], ratings[g.away_club_id]
        expected_home = 1 / (1 + 10 ** (-(r_home + home_advantage - r_away) / 400))
        actual_home = 1.0 if g.hg > g.ag else (0.5 if g.hg == g.ag else 0.0)
        weight = {"domestic_cup": CUP_WEIGHT, "international_cup": europe_weight}.get(g.competition_type, 1.0)
        change = k * weight * margin_multiplier(g.hg - g.ag) * (actual_home - expected_home)

        ratings[g.home_club_id] = r_home + change
        ratings[g.away_club_id] = r_away - change
        history.append((g.date, g.home_club_id, r_home + change))
        history.append((g.date, g.away_club_id, r_away - change))

    history = pd.DataFrame(history, columns=["date", "club_id", "elo"])
    return ratings, history


def newcomer_rating(club, game, ratings, league_of):
    """A club seen for the first time: before 2013 everyone starts at 1500 (burn-in).
    Later newcomers are usually promoted clubs, so they start at the 20th percentile
    of the league they join, not at 1500 (which would overrate them)."""
    if pd.Timestamp(game.date) < pd.Timestamp("2013-07-01") or game.competition_type != "domestic_league":
        return START_RATING
    peers = [r for c, r in ratings.items() if league_of.get(c) == game.competition_id and c != club]
    return float(np.percentile(peers, 20)) if len(peers) >= 5 else START_RATING


def ratings_on(history, day):
    """Each club's rating after its last game on or before `day`."""
    past = history[history["date"] <= pd.Timestamp(day)]
    return past.groupby("club_id").last()["elo"].rename(f"elo_{day}")
