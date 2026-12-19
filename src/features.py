"""Build the model table (one row per player) for any snapshot date."""
import numpy as np
import pandas as pd

TRACKED = ["GB1", "ES1", "IT1", "L1", "FR1", "PO1", "NL1",
           "TR1", "BE1", "GR1", "SC1", "DK1", "UKR1", "RU1"]

GAMES_PER_CLUB = {"GB1": 38, "ES1": 38, "IT1": 38, "L1": 34, "FR1": 34, "PO1": 34, "NL1": 34,
                  "TR1": 34, "BE1": 30, "GR1": 26, "SC1": 33, "DK1": 22, "UKR1": 30, "RU1": 30}

POSITION_GROUPS = {
    "Goalkeeper": "GK",
    "Centre-Back": "CB",
    "Left-Back": "FB", "Right-Back": "FB",
    "Defensive Midfield": "CM", "Central Midfield": "CM",
    "Attacking Midfield": "AM/W", "Left Winger": "AM/W", "Right Winger": "AM/W",
    "Left Midfield": "AM/W", "Right Midfield": "AM/W",
    "Centre-Forward": "FW", "Second Striker": "FW",
}


def build_model_table(con, snapshot, elo_path="../data/processed/club_elo.parquet"):
    # NEW: work out the season dates from the snapshot
    snap = pd.Timestamp(snapshot)
    season_start = f"{snap.year - 1}-07-01"
    prev_start = f"{snap.year - 2}-07-01"
    prev_end = f"{snap.year - 1}-06-30"

    # Cell 2 (SNAPSHOT -> snapshot)
    base = con.sql(f"""
        WITH ranked AS (
            SELECT player_id, date AS value_date, market_value_in_eur,
                   current_club_id, current_club_name,
                   player_club_domestic_competition_id AS league,
                   ROW_NUMBER() OVER (PARTITION BY player_id ORDER BY date DESC) AS rn
            FROM player_valuations
            WHERE date <= '{snapshot}'
        )
        SELECT r.player_id, r.value_date, r.market_value_in_eur, r.current_club_id,
               r.current_club_name, r.league,
               p.name, p.date_of_birth, p.sub_position, p.foot, p.height_in_cm,
               p.contract_expiration_date, p.international_caps
        FROM ranked AS r
        JOIN players AS p ON r.player_id = p.player_id
        WHERE r.rn = 1
          AND r.value_date >= DATE '{snapshot}' - INTERVAL 365 DAY
        ORDER BY r.player_id   -- fixed row order, so every run gives the same split and model
    """).df()

    # Cell 3 (SNAP -> snap)
    base["log_value"] = np.log(base["market_value_in_eur"])
    base["age"] = (snap - pd.to_datetime(base["date_of_birth"])).dt.days / 365.25
    base["age_sq"] = base["age"] ** 2
    base["years_left"] = (pd.to_datetime(base["contract_expiration_date"]) - snap).dt.days / 365.25

    # Cell 4 (model_df -> df; CHANGED: '2025-07-01' -> {season_start})
    df = base[base["league"].isin(TRACKED)].copy()

    clubs = con.sql(f"""
        SELECT home_club_id AS club_id FROM games
        WHERE competition_id IN {tuple(TRACKED)} AND date BETWEEN '{season_start}' AND '{snapshot}'
        UNION
        SELECT away_club_id FROM games
        WHERE competition_id IN {tuple(TRACKED)} AND date BETWEEN '{season_start}' AND '{snapshot}'
    """).df()["club_id"]
    df = df[df["current_club_id"].isin(clubs)].copy()

    # Cells 5-6 (CHANGED: '2025-07-01' -> {season_start})
    perf = con.sql(f"""
        SELECT player_id,
               COUNT(*)                                                     AS apps,
               SUM(minutes_played)                                          AS minutes,
               SUM(goals)                                                   AS goals,
               SUM(assists)                                                 AS assists,
               SUM(minutes_played) FILTER (WHERE competition_id IN {tuple(TRACKED)}) AS league_minutes,
               SUM(minutes_played) FILTER (WHERE competition_id = 'CL')     AS cl_minutes,
               SUM(minutes_played) FILTER (WHERE competition_id = 'EL')     AS el_minutes
        FROM appearances
        WHERE date BETWEEN '{season_start}' AND '{snapshot}'
        GROUP BY player_id
    """).df()
    df = df.merge(perf, on="player_id", how="left")
    perf_cols = ["apps", "minutes", "goals", "assists", "league_minutes", "cl_minutes", "el_minutes"]
    df[perf_cols] = df[perf_cols].fillna(0)

    # Cell 7 (CHANGED: now f-string with prev_start / prev_end)
    prev = con.sql(f"""
        SELECT player_id, SUM(minutes_played) AS minutes_prev
        FROM appearances
        WHERE date BETWEEN '{prev_start}' AND '{prev_end}'
        GROUP BY player_id
    """).df()
    df = df.merge(prev, on="player_id", how="left")
    df["minutes_prev"] = df["minutes_prev"].fillna(0)

    # Cell 8
    df["minutes_share"] = (df["league_minutes"] / (df["league"].map(GAMES_PER_CLUB) * 90)).clip(upper=1)
    df["ga_p90"] = (df["goals"] + df["assists"]) / (df["minutes"] / 90)
    df.loc[df["minutes"] < 450, "ga_p90"] = np.nan

    # Cell 10
    df["pos_group"] = df["sub_position"].map(POSITION_GROUPS)

    # Cell 11 (CHANGED: the Elo column name depends on the date)
    elo = pd.read_parquet(elo_path)
    elo = elo[["club_id", f"elo_{snapshot}"]].rename(
        columns={"club_id": "current_club_id", f"elo_{snapshot}": "club_elo"})
    df = df.merge(elo, on="current_club_id", how="left")

    # Cell 12 (CHANGED: also drop players without a birth date)
    df = df[df["pos_group"].notna() & df["age"].notna()].copy()
    df["international_caps"] = df["international_caps"].fillna(0)
    df["contract_missing"] = df["years_left"].isna().astype(int)
    df["years_left"] = df["years_left"].clip(lower=0)
    df["years_left"] = df["years_left"].fillna(df.groupby("league")["years_left"].transform("median"))
    df["height_in_cm"] = df["height_in_cm"].astype(float).fillna(
        df.groupby("pos_group")["height_in_cm"].transform("median"))
    df["foot"] = df["foot"].fillna("unknown")
    df["low_minutes"] = (df["minutes"] < 450).astype(int)
    df["ga_p90"] = df["ga_p90"].fillna(df.groupby("pos_group")["ga_p90"].transform("median"))

    # NEW: the extra columns from 06_models Cell 1, so every table is model-ready
    df["cl_games"] = df["cl_minutes"] / 90
    df["el_games"] = df["el_minutes"] / 90
    df["prev_games"] = df["minutes_prev"] / 90
    df["elo_100"] = df["club_elo"] / 100
    df["international_caps"] = df["international_caps"].astype(float)
    return df