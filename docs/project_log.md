# Project log: What's a footballer really worth?

A running record of every step, decision and finding, kept up to date as the project goes.
It's the raw material for the final README, the pipeline documentation and the LinkedIn post.

**Repo:** github.com/Pratk0310/transfer-value-model
**Goal:** model a "fair value" for footballers from pre-transfer information, then compare it with what clubs actually paid in the summer 2026 window (top 5 European leagues), and track how those signings performed in 2026–27 up to the winter break.

---

## Pipeline overview

| Stage | What | Status | Where |
|---|---|---|---|
| 0 | Environment: Python, VS Code, Git, GitHub | ✅ Done (3 Dec 2026) | `requirements.txt`, `notebooks/00_setup_check.ipynb` |
| 1 | Open Transfermarkt dataset → "before the window" player snapshot | ✅ Done (8 Dec 2026) | `notebooks/01_data_load.ipynb` |
| 2 | Summer 2026 fees from Wikipedia (all 5 leagues) | ✅ Done (8 Dec 2026) | `notebooks/02_wikipedia_fees.ipynb`, `src/download_club_pages.py`, `src/wiki_fees.py`, `src/build_summer_fees.py` |
| 3a | Club strength: our own Elo ratings (buyer and seller) | ✅ Done (9 Dec 2026) | `src/club_elo.py`, `src/build_club_strength.py` |
| 3b | Player performance rating (Understat xG data, 2025–26 and 2026–27) | ⏸ Waiting: Understat offline since 9 Dec | `src/download_understat_clubelo.py` |
| 4 | EDA | ✅ Done (13 Dec 2026) | `notebooks/04_eda.ipynb` |
| 5 | Feature engineering | ✅ Done (13 Dec 2026) | `notebooks/05_features.ipynb` → `data/processed/model_table_2026-06-14.parquet` |
| 6 | Models: OLS hedonic baseline → XGBoost → SHAP | ⏳ To do | |
| 7 | Valuation: fair value vs fee → overpaid / bargain; backtest on summer 2025 | ⏳ To do | |
| 8 | README, charts, LinkedIn carousel and post | ⏳ To do | |

---

## Data sources

| Source | Used for | Notes |
|---|---|---|
| `transfermarkt-datasets` (github.com/dcaribou/transfermarkt-datasets), DuckDB file | Player profiles, valuation history, appearances, clubs, transfers up to early July 2026 | Open dataset built from Transfermarkt data. **Updates paused, current to 6 July 2026**, so it's used as the pre-window snapshot. |
| Wikipedia: *List of English football transfers summer 2026* | Premier League fees | One table with fees in £ |
| Wikipedia: 2026–27 league season pages (PL, La Liga, Serie A, Bundesliga, Ligue 1) | Official club lists per league, plus links to club articles | |
| Wikipedia: 2026–27 club season pages (La Liga, Serie A, Bundesliga, Ligue 1) | Fees for those four leagues | Coverage varies by club (see Stage 2) |
| Understat | Player xG, xA, xGChain, xGBuildup (2024–25 to 2026–27) | **Offline since 9 Dec 2026** ("We will come back soon" page). Download script ready. |
| Open dataset `games` table | 79,389 match results 2012–Jun 2026 (leagues, domestic cups, European cups) | Used to calculate our own club Elo ratings |
| Club Elo archive (github.com/tonyelhabr/club-rankings, Mar 2023–Jan 2026) | Checking our Elo ratings | Club Elo's own API (api.clubelo.com) was unreachable on 9 Dec 2026. Extract kept in `data/raw/` (not on GitHub). |

Transfermarkt itself is **not** scraped: its terms prohibit automated access.
FBref was ruled out for advanced stats: it lost its Opta advanced data in January 2026.
SofaScore / FotMob match ratings were considered (9 Dec) and ruled out: FotMob's terms forbid scraping and reuse, the ratings are a black box, and we'd need them for thousands of players. We build our own transparent rating instead.

---

## Stage 0: Environment setup (1–4 Dec 2026)

**Final setup:** Windows PC · Miniconda · conda env `football` (Python 3.12, from conda-forge) · VS Code with Python and Jupyter extensions · Git for Windows · GitHub account `Pratk0310` · project at `C:\Users\user\projects\transfer-value-model`.

Problems hit and how they were fixed:
| Problem | Cause | Fix |
|---|---|---|
| `conda init powershell` failed ("needs sudo") | Documents folder synced by OneDrive with a non-ASCII path | Use Command Prompt as VS Code's default terminal; `conda init cmd.exe` |
| Project folder location | Documents is OneDrive-synced, and OneDrive locks Git/data files | Project kept outside OneDrive, in `C:\Users\user\projects\` |
| `CondaToSNonInteractiveError` | Anaconda default channel requires accepting its Terms of Service | Created env from conda-forge: `conda create -n football -c conda-forge --override-channels python=3.12` |
| `requirements.txt` not found | Terminal was in Downloads | `cd` into the project folder; open the folder in VS Code |
| `ModuleNotFoundError: duckdb` in notebook | Notebook ran on an older system Python 3.14, not the env | Selected the `football` kernel |
| Git started tracking Downloads; VS Code tried to publish it | `git init` / Publish run while Downloads was the open folder | Cancelled; deleted empty `Pratk0310/Downloads` repo (nothing uploaded); removed `Downloads\.git`; reopened the correct folder |
| Source Control disabled | VS Code Restricted Mode on a new folder | Trusted the `projects` folder |

**Lesson:** always check the terminal path and the VS Code folder name before running Git commands.

---

## Stage 1: Open dataset and player snapshot (3–8 Dec 2026)

Notebook: `notebooks/01_data_load.ipynb`

**Steps**
1. Downloaded `transfermarkt-datasets.duckdb` (~210 MB) to `data/raw/` (git-ignored).
2. Explored the 12 tables (`SHOW TABLES`, `DESCRIBE`).
3. Identified top 5 league IDs: `GB1` Premier League, `ES1` La Liga, `IT1` Serie A, `L1` Bundesliga, `FR1` Ligue 1.
4. Joined `transfers` with `clubs` to keep transfers into top 5 clubs.
5. Validated on the summer 2025 window: the top 15 fees match the real biggest deals (Isak €145m, Wirtz €125m, Ekitiké €95m, …).
6. Measured the summer 2026 coverage gap.
7. Built the latest valuation per player as of the snapshot date (window function `ROW_NUMBER() OVER (PARTITION BY player_id ORDER BY date DESC)`).
8. Added profiles from `players` (pandas left merge), filtered to active players, validated the top 10 (Yamal, Haaland, Mbappé, Olise, Pedri, Vinícius, Vitinha, João Neves, Kvaratskhelia, Bellingham).
9. Saved `data/processed/players_snapshot_2026-06-14.parquet`.

**Key numbers**
- Players with any valuation: 41,528 → **active (valued within 365 days): 19,364** → **in top 5 leagues: 3,024** (consistent with 96 clubs × ~30 players).
- Summer transfers into top 5 clubs in the dataset: **2025: 1,847 (542 paid)** vs **2026: 681 (76 paid)**, with the last 2026 date on 15 Aug 2026. So the dataset holds ~15% of summer 2026 paid deals, and fees must come from Wikipedia.

**Data decisions**
- **Snapshot date: 14 June 2026**, the day before the summer window opened. Only information known before the window is used as model input (no look-ahead).
- **Filter leagues by ID, never by name**: Austria's league (`A1`) is also called "bundesliga".
- **Ignore `transfer_season`**: it's text, so it sorts wrongly ("99/00" > "27/28"), and labels don't match dates (25/26 spans 2016–2030). `transfer_date` is used instead.
- **Exclude future-dated transfers**, e.g. Korean military-service returns (Gimcheon Sangmu) pre-dated to 2028.
- **Active players only**: latest valuation within 365 days of the snapshot. The median valuation age across all players was 740 days because retired/inactive players are included.
- **Type mismatch fixed**: `clubs.club_id` is VARCHAR while `transfers.to_club_id` is INTEGER, so the join uses `CAST(to_club_id AS VARCHAR)`.
- **Stale valuations flagged**: e.g. Zadok Yohanna, €28m fee vs €0.5m value. A rule for fast-rising young players is still to be decided.

**Caveat:** profile fields (contract expiry, current club) are as of July 2026, so they may already reflect a few early summer moves.

---

## Stage 2: Summer 2026 fees from Wikipedia (8 Dec 2026 →)

Notebook: `notebooks/02_wikipedia_fees.ipynb` · Script: `src/download_club_pages.py`

**Approach:** download each page once (polite User-Agent, 1 s pause between requests), save the raw HTML in `data/raw/` for reproducibility, and parse offline.

### Premier League: England transfer list ✅
- Page has 2 tables: transfers (`Date | Player | Moving from | Moving to | Fee`) and loans.
- Dates appear once per day and are filled down by `pd.read_html`.
- Fees carried footnote markers (`Free[416]`), stripped with the regex `\[[^\]]*\]`.
- `clean_fee()`: "Free" → 0, "Undisclosed" → missing, "£34.5m" / "£600,000" / "€20m" → € millions. Tested on known examples; **0 unparsed fees** on the page.
- **Exchange rate: £1 = €1.17** (summer 2026 average; BoE reference ~1.167–1.170 in early August 2026).
- Summer window (15 Jun–1 Sep 2026): **734 transfers, 406 with a known fee, 139 paid**. 44% of all rows are "Undisclosed".
- Biggest: Enzo Fernández → Man City £125m (€146m), Morgan Rogers → Chelsea (€137m), Elliot Anderson → Man City (€136m), Barcola → Liverpool (€124m), Tonali → Spurs (€108m).
- **Cross-check with the open dataset:** Gordon → Barcelona €81.1m (Wikipedia) vs €80.0m (Transfermarkt); Jacquet → Liverpool €64.4m vs €63.6m. They agree within ~1–2%.
- Saved: `data/processed/wiki_england_summer_2026.parquet` (not yet filtered to Premier League buyers).

### Club lists ✅
- Parsed from the 2026–27 season pages' stadium tables, with links to each club's article (`extract_links="body"`): GB1 20 · ES1 20 · IT1 20 · L1 18 · FR1 18 = **96 clubs**.
- Club season page title pattern: `2026–27_<club article>_season`.

### La Liga, Serie A, Bundesliga, Ligue 1 ✅
- **Finding:** the Spanish, German and French transfer lists have **no fees** (squad-style "Player (from Club)"). The Italian list has fees in theory, but only **6 disclosed** in-window (302 undisclosed, 319 loans).
- **Decision (8 Dec):** hybrid scope covering all 5 leagues. Premier League from the England list; the other four from **club season pages**. Coverage gaps reported honestly.
- Club season pages downloaded with `src/download_club_pages.py`: **62 of 76 exist**. Missing (no 2026–27 page): Cagliari, Frosinone, Lecce, Parma, Sassuolo, Torino, Udinese, Angers, Auxerre, Brest, Le Mans, Lorient, Nice, Toulouse.
- Club page layouts vary (13+ column layouts; some two-row headers like `('Fee', 'Summer')`). The parser identifies incoming tables by the **nearest heading above each table** ("In", "Transfers in", "Loans in", "Other acquisitions") and skips "Out", "Loan returns", "Loans ended", squad lists and the winter window.
- Some pages have no fee column (Real Madrid, Real Betis, Espanyol, Deportivo) or no transfer section at all (Augsburg); some fee columns only say "Transfer" (treated as undisclosed).

### Fee parsing rules (`src/wiki_fees.py → parse_fee`)
| Text on the page | Result |
|---|---|
| £34.5m / £600,000 | permanent, converted at £1 = €1.17 |
| €1,000,000 / €5m / €48.5 million | permanent |
| €16,4m (decimal comma) | 16.4, not 164 |
| €70m + €10m variables | base 70, total 80 |
| €10m–€15m (incl. bonuses) | base 10, total 15 |
| Free / Free transfer / End of contract | free, 0 |
| Loan / Loan (€1m) / €2.5m (loan) | loan (loan fee kept if given) |
| €4.7m (from loan to definitive purchase) | permanent 4.7 |
| Loan return / End of loan / Loan extended | dropped (not a signing) |
| Undisclosed / Transfer / — / N/A | undisclosed |

### Combining sources (`src/build_summer_fees.py`)
- **Window:** 3 Feb – 5 Sep 2026 (the day after the winter window closed, to deadline day 1 Sep plus deals announced 2–3 Sep). Free agents signed after the window (e.g. Carvajal → Getafe, 13 Oct) are excluded.
- **Buyer must be one of the 96 clubs** in a top 5 league in 2026–27 (from the season pages).
- **Club-name aliases:** Milan → AC Milan, Inter → Inter Milan, "Strasborug" (a typo on Wikipedia) → Strasbourg.
- **De-duplication:** one row per player + buying league. Where several sources report the same deal, the row with a disclosed fee wins, then source priority: Premier League buyers: England list > Italy list > club page > dataset; other leagues: club page > England list > Italy list > dataset.
- **Open dataset rows:** only its **paid** moves are added (its fee-0 rows mix free transfers, loans and loan returns).
- **Add-ons decision:** `fee_base_eur_m` (guaranteed fee) is the main figure; `fee_total_eur_m` keeps base + add-ons where listed. Note: the England list sometimes quotes totals, club pages usually base + variables separately (e.g. Gordon: €70m base on Barcelona's page vs €81m on the England list).
- **Player linking** (to join with the June 2026 player snapshot), in order: same move in the dataset → exact name (club must fit, or a lone match must be an active player) → same words reordered ('Lee Kang-in' = 'Kang-in Lee') → first initial + surname + club ('Andy Robertson' = 'Andrew Robertson'). Manual alias: 'Sávio' = 'Savinho' (Transfermarkt name). A naive unique-name match had wrongly linked him to a different Sávio at Rio Ave; the stricter rules fixed it.
- Names normalised: accents removed, special letters transliterated (ð→d, ø→o, æ→ae, ß→ss…), footnotes and brackets removed.

### Results (8 Dec 2026)
- **676 signings** by top 5 clubs; **315 with a disclosed fee**, totalling **€6.03bn** (base fees). *(Revised on 9 Dec to 667 signings / 307 fees / €5.99bn after the fixes in Stage 3.)*

| League | Disclosed fees | Spend (€m) | Median (€m) | Largest (€m) |
|---|---|---|---|---|
| Premier League | 98 | 3,575 | 27.0 | 146.2 |
| Serie A | 92 | 1,040 | 6.0 | 74.0 |
| Bundesliga | 65 | 639 | 5.0 | 55.0 |
| La Liga | 34 | 436 | 4.5 | 70.0 |
| Ligue 1 | 26 | 337 | 7.8 | 50.0 |

- Biggest deals: Enzo Fernández → Man City €146m, Morgan Rogers → Chelsea €137m, Elliot Anderson → Man City €136m, Barcola → Liverpool €124m, Tonali → Spurs €108m, Mateus Fernandes → Spurs €99m, Bouaddi → Man City €95m, Bruno Guimarães → Arsenal €88m, Savinho → Spurs €88m, Baleba → Man Utd €76m, Gonçalo Ramos → AC Milan €74m.
- **Cross-check:** 55 deals have a fee from 2+ sources; **median gap 0%**. Larger gaps are explained by add-ons (Gordon, Rodri, Hincapié).
- **Player linking:** 553 of 676 signings linked to a Transfermarkt `player_id`; **272 of 315 disclosed-fee deals, covering 96.9% of disclosed spend**. The unlinked are mostly academy/lower-league players not in the open dataset (e.g. from the Championship), so they have no pre-transfer features anyway.
- **Limitations to state publicly:** Premier League fees are near-complete; other leagues depend on club pages (14 clubs have none, a few pages lack fee columns); undisclosed fees are common outside England; La Liga and Ligue 1 totals are therefore understated.

**Outputs** (in `data/processed/`, git-ignored, rebuilt by running the scripts):
- `summer_2026_signings.parquet` / `.csv`: one row per signing with player, `player_id`, match method, buyer, league, seller, date, fee status, base and total fee (€m), raw fee text, source, number of sources, and min/max fee across sources
- `summer_2026_coverage.csv`: per club, whether a page existed, signings found, disclosed fees
- `clubs_wiki.csv`: the 96 clubs with league and Wikipedia article

**To reproduce:** `python src/download_club_pages.py` then `python src/build_summer_fees.py`.

---

## Stage 3: Club strength and player rating (9 Dec 2026 →)

### Design decisions (9 Dec)
- **Player rating:** our own position-adjusted rating instead of SofaScore-style match ratings. Plan: Understat stats per 90 (npxG, xA, xGChain, xGBuildup, shots, key passes), shrunk towards the position average for low-minute players, z-scored within position group (CB, FB, CM, AM/W, FW) using Transfermarkt positions, combined with role-based weights set from football logic (not learned from market value, to avoid circularity), reported as a 0–100 percentile. Checks: top 10 per position, season-to-season stability, relation to market value. Limits: no defensive stats in Understat; goalkeepers not covered; players from non-top-5 leagues get a fallback rating from dataset goals/assists/minutes.
- **Club strength, two separate roles:**
  - *Selling club* (club before the window) goes **into the fair-value model**: a player at a strong club is worth more.
  - *Buying club* goes **only into the overpaid/bargain analysis** ("do strong/rich clubs pay more than fair value?"). It must not enter fair value, otherwise rich buyers would make their own signings look fair by definition.
  - Interest from several clubs / bidding wars: no reliable open data. Stated as a limitation.
- **Model plan:** build v1 without xG (dataset stats + Elo) now; add Understat as an upgrade when it's back, and report the accuracy gain from xG.

### Understat outage
- 9 Dec 2026: both Understat's data endpoint and its pages return a maintenance page ("We will come back soon"), confirmed from two networks. `src/download_understat_clubelo.py` is ready (data endpoint first, embedded-page fallback). Re-run when the site is back.

### Our own Elo ratings (`src/club_elo.py`)
- Club Elo's API was unreachable (connection timeout from India; host not resolving from elsewhere), so we calculate Elo from the dataset's 79,389 match results (leagues, domestic cups, European competitions, Jul 2012 – Jun 2026).
- Method: standard Elo. Expected result from the rating gap plus home advantage; rating change = K × weight × margin multiplier × (actual − expected). Margin multiplier from World Football Elo (1, 1.5, (11+GD)/8). Domestic cups weigh 0.5; **European games weigh more**, because they're what links the leagues to each other.
- Newcomers: everyone starts at 1500 in 2012–13 (burn-in). Later newcomers, and clubs returning after 300+ days away (promoted again), start at the **20th percentile of the league they join**, not at 1500.
- Tuning: grid search over K (15–40), home advantage (50–80) and European weight (1–6), scored by correlation with Club Elo's published ratings on 14 Jun 2024, 14 Jun 2025 and 14 Jan 2026 (~200 clubs in 9 leagues). Chosen: **K = 30, home advantage = 50, European weight = 4**.
- **Result: correlation with Club Elo 0.92 / 0.93 / 0.92** on the three check dates (first untuned version: 0.87). Our scale is wider than Club Elo's (top clubs ~2,250 vs ~2,000); only relative strength matters for the model.
- Strongest clubs on 14 Jun 2026 (our Elo): PSG, Bayern, Arsenal, Barcelona, Real Madrid, Man United, Man City, Leverkusen, Atlético, Inter.

### Club strength attached to signings (`src/build_club_strength.py`)
- 96 top 5 clubs (Wikipedia names) matched to dataset club IDs: 92 automatically/with a short manual list; 4 promoted clubs not in the dataset at all (Coventry City, Racing Santander, SV Elversberg, Le Mans).
- Promoted clubs with no recent league/European games (the four above, plus Monza and Troyes, whose ratings were frozen at their last relegation) get the **20th percentile of their 2026–27 league**. Cup games are ignored for this check, because relegated clubs still play cup ties.
- `buyer_elo` for all 667 signings; `seller_elo` for 531 (sellers outside the dataset's coverage, e.g. Championship clubs, have none).

### Fixes to the signings table made along the way (9 Dec)
- **False club match caught:** "Stoke City" had matched "Manchester City" through the shared word "City". Club matching now ignores generic words (city, united, town, real, FC…) and requires a shared distinctive word (`match_club_name` in `src/wiki_fees.py`).
- **Relegated buyers removed:** the dataset files clubs under their last tracked league, so some of its "top 5" moves were to clubs not in a top 5 league in 2026–27 (Pisa, Southampton, Stoke City, Swansea, Wolves). Now dropped.
- **Spelling duplicates merged:** same buyer + nearly the same name (≥ 0.88 similarity), e.g. "Dastan Satpaev" / "Satpayev" at Chelsea, is now one signing.
- Updated totals: **667 signings, 307 with a disclosed fee (€5.99bn)**: Premier League 93 (€3.55bn), Serie A 89 (€1.03bn), Bundesliga 65 (€0.64bn), La Liga 34 (€0.44bn), Ligue 1 26 (€0.34bn).
- A handful of players moved twice in the window (e.g. Openda: Leipzig → Juventus, then loaned to Lyon; Alajbegović: back to Leverkusen, then sold to Juventus). Both moves are kept as separate events.

**Outputs:** `data/processed/club_elo.parquet` (every club, Elo on 14 Jun 2026 and 14 Jun 2025), `data/processed/top5_clubs_2026_27.csv` (96 clubs with dataset ID and Elo), `summer_2026_signings` now with `buyer_elo`, `seller_club_id`, `seller_elo`.
**To reproduce:** `python src/build_summer_fees.py` then `python src/build_club_strength.py`.

---

## Stage 4: Exploring the data (11 Dec 2026 →)

Notebook: `notebooks/04_eda.ipynb` (written by Pratik, cell by cell).

### Findings so far
- **Fees are right-skewed** (most under €10m, a tail to €146m) and roughly **log-normal**: bell-shaped on a log scale. Decision: the model predicts **log(value)**, so errors are judged in percentages, big deals don't dominate, and coefficients read as % effects.
- **Round-number clustering:** spikes at €1m, €5m, ~€25m, €40m. Clubs negotiate in round numbers.
- **League gap:** median disclosed fee: Premier League €30.1m vs €4.5–7.8m elsewhere (4–7×). Mean/median ratio highest in La Liga (2.8): two markets in one league (Barcelona/Real/Atlético vs the rest). La Liga and Ligue 1 have few disclosed fees (34, 26), so they're less certain.
- **KDE by league:** Premier League peak ~€30–40m; others ~€4–8m; La Liga shows a second bump at €30–60m.
- **Age:** median fee peaks at 21–24 (€19.9m), roughly halves after 24, €7m for 30+. Big fees (> €50m) are almost all at ages 18–27. The effect is non-linear, so the model uses age and age². Caveat: selection bias (only transferred players are visible).
- **Fee ÷ pre-window market value:** median **1.00** (the typical deal is priced at the Transfermarkt value); mean 1.54 is pulled up by outliers. Extreme high ratios are teenagers whose valuations hadn't caught up (Zadok Yohanna 50×, Jules Ahoka 33×, Lucca Brughmans 8.8×), the stale-valuation issue.

### Bug found through EDA and fixed (11 Dec)
- Extreme *low* ratios exposed a scraping bug: Nick Woltemade → Juventus "€3.6m" against a €55m value was a **loan fee**. Some club pages (e.g. Juventus) state loans and loan returns only in a **Notes** column, which the parser didn't read.
- Fix in `src/wiki_fees.py`: (1) also read the Notes column; (2) a loan counts as permanent only if the text says "definitive", "permanent", "redeem" or "from loan to" ("From loan to definitive purchase", e.g. Højlund → Napoli €44m). "Obligation to buy" in a "Loans in" table stays a loan, because the fee shown is only the loan fee (e.g. Moise Kean €5m).
- Effect: only 10 Juventus rows changed. Woltemade, Sarr and Grabara became loans; Vicario and Corradi were marked as loans; 5 loan returns (Rugani, Douglas Luiz, Nico González, Ripani, Cat Berro) were removed.
- New totals: **662 signings, 304 disclosed fees, €5.98bn**; Serie A 86 disclosed (€1.02bn).

### More findings (11–13 Dec)
- **Premium vs buying-club strength (our Elo):** correlation of log(fee ÷ value) with buyer Elo = **0.19**, weak. The pattern is driven by **league, not strength**: Premier League clubs sit above 1× at every Elo level, while the very strongest clubs (Elo > 2,000: Barcelona, Real Madrid, PSG, Bayern, Arsenal) pay about 1.0×. Interpretation: the premium follows **money and bargaining power**, not football strength (Elo measures strength, not wealth).
- **Median fee ÷ market value by buying league:** Premier League **1.36**, Serie A 0.97, Ligue 1 0.93, Bundesliga 0.87, La Liga **0.75**. Headline candidate: "Premier League clubs pay a 36% premium". To be re-tested against our own fair value (Stage 7).
- **Position** (6 groups from Transfermarkt sub-positions: GK, CB, FB, CM, AM/W, FW; 47 signings without a position): median fees €10–17m for every group (forwards lowest at €10.3m); median premium 1.0–1.1 everywhere. **League and age matter far more than position for price.** Position stays in the model, because it changes how performance is valued.
- **Contract length** (years left on 1 Jul 2026; median 3): players with **≤ 1 year left: median fee €6.5m, premium 0.91** (sold ~9% below value: the seller risks losing them for free); 1–2 years 1.12; 2–3 years 1.06; 3+ years 1.06 (median fee €21m). Caveat: for ~70 deals done before early July, the dataset already shows the *new* contract, which inflates the 3+ group.
- Notebook lesson: cells that merge/add columns are not safe to run twice (a second merge creates `_x`/`_y` columns → KeyError). Re-run with Restart → Run All.

### What EDA means for the model (inputs for Stage 5)
| Finding | Model choice |
|---|---|
| Values/fees log-normal | Target = log(market value) |
| Age effect rises, then falls after ~24–27 | age and age² |
| Big league gap | league of the player's club |
| Club context | selling-club Elo |
| Contract length matters | years left on contract |
| Position changes how performance counts | position group (and interactions in XGBoost) |
| Buyer pays more in the Premier League | buyer/league **not** in fair value; used in Stage 7 analysis |

---

## Stage 5: Feature engineering (13 Dec 2026)

Notebook: `notebooks/05_features.ipynb` (written by Pratik). Output: `data/processed/model_table_2026-06-14.parquet`, **7,375 players × 15 features**, no missing values.

### Steps
1. **Base table:** every active player's latest valuation as of 14 Jun 2026 (valued within 365 days) plus profile → 19,364 players. The median player is worth €550k.
2. **Target:** `log_value` = natural log of market value.
3. **Training sample restricted to the 14 leagues with match data** in the dataset (GB1, ES1, IT1, L1, FR1, PO1, NL1, TR1, BE1, GR1, SC1, DK1, UKR1, RU1) → **7,378 players**. Rule: only train on rows where the inputs are actually measured (players in Argentina, MLS, Brazil… have values but no appearance data, so they would look like non-players). Consequence: signings bought from outside these leagues can't be valued by the model.
4. **2025/26 performance** from `appearances` (1 Jul 2025 – 14 Jun 2026, all competitions): appearances, minutes, goals, assists, league minutes, Champions League minutes, Europa League minutes (the Conference League main stage isn't in the data). Missing after the merge = didn't play → filled with 0. 1,076 players had 0 minutes.
5. **minutes_share** = league minutes ÷ (games per club × 90), capped at 1 (games per club: 38 GB1/ES1/IT1; 34 L1/FR1/PO1/NL1/TR1; 33 SC1; 30 BE1/UKR1/RU1; 26 GR1; 22 DK1). The "manager's trust" signal, comparable across league lengths.
6. **ga_p90** = (goals + assists) per 90, blanked under 450 minutes (too noisy).
7. **Position groups** (GK, CB, FB, CM, AM/W, FW); 3 players without a position dropped.
8. **Club strength:** our Elo of the player's club on 14 Jun 2026 (selling side only); all 7,375 matched.
9. **Missing values:** caps → 0 (none listed = never capped); contract → `contract_missing` flag + league median (negatives clipped to 0); height → position median; foot → "unknown"; ga_p90 for < 450 min → `low_minutes` flag + position median. ("fill + flag": the model can learn whether the gap itself means something.)

### Correlations with log value (first signal check)
years_left 0.50 · minutes_share 0.47 · cl_minutes 0.41 · ga_p90 0.27 · age −0.13.
- Contract length correlates partly in reverse (clubs give long contracts to players they already value), so correlation ≠ causation.
- Age looks weak only because its effect is curved (up, then down). Correlation measures straight lines, hence age².
- ga_p90 is weak because defenders and goalkeepers rarely score, so performance must be judged within position (Understat would help).

### Final features
`age, age_sq, years_left, contract_missing, minutes_share, ga_p90, low_minutes, cl_minutes, el_minutes, club_elo, international_caps, height_in_cm, league, pos_group, foot`. The buying club is deliberately not included.

---

## Open questions / to do
- [x] Add-ons: base fee is the main figure; total (with add-ons) kept alongside (decided 8 Dec).
- [ ] Stale-valuation rule for fast-rising young players.
- [ ] Some players' "club before" in the dataset is a loan club (e.g. Palestra at Cagliari, owned by Atalanta). Fine for features, but worth noting in EDA.
- [ ] Cut-off date for 2026–27 performance data (proposed: 31 Dec 2026, same for all leagues).
- [ ] Re-run `src/download_understat_clubelo.py` once Understat is back; then build the xG-based rating.
- [ ] If Understat stays down: fallback for 2026–27 performance from FBref basic stats (≤ 10 requests/minute allowed).
- [ ] January 2027 signings are out of scope (possible follow-up post).
- [ ] Backtest the method on summer 2025 signings vs their 2025–26 performance.

---

## Session log
| Date | Work done |
|---|---|
| 1 Dec 2026 | Project idea, pipeline plan, scope choices (open dataset + scraping practice, top 5 leagues, both post angles) |
| 3 Dec 2026 | Stage 0 setup; first commit; data downloaded; first SQL queries |
| 4 Dec 2026 | Published to GitHub; explored transfers/competitions; found data-quality issues |
| 8 Dec 2026 | JOIN; 2025 validation; 2026 coverage gap; player snapshot; England fees scraped and cleaned; club lists; scope decision for other leagues; club pages downloaded (62/76); full fee pipeline built (`wiki_fees.py`, `build_summer_fees.py`): 676 signings, 315 disclosed fees (€6.03bn), 97% of disclosed spend linked to player IDs. Stage 2 complete. |
| 9 Dec 2026 | Decided on our own player rating (not SofaScore) and two roles for club strength (seller → model, buyer → overpay analysis). Understat offline; Club Elo API unreachable. Built our own Elo from 79k matches (0.92 correlation with Club Elo after tuning); attached buyer/seller strength to signings; fixed a false club match, removed relegated buyers, merged spelling duplicates (667 signings, 307 disclosed fees). |
| 11 Dec 2026 | Stage 4 EDA started (notebook written by Pratik): fee distribution (log-normal → model on log value), league gap, KDE by league, age vs fee, fee ÷ value. EDA exposed a loan-parsing bug (Notes column); fixed in `wiki_fees.py` (662 signings, 304 disclosed fees, €5.98bn). |
| 12–13 Dec 2026 | EDA finished: premium vs buyer Elo (weak, league-driven), premium by league (PL 1.36 → La Liga 0.75), position (little effect), contract length (≤1 yr sells at 0.91×). Model input list drafted. |
| 13 Dec 2026 | Stage 5 done (notebook written by Pratik): model table of 7,375 players × 15 features from 14 leagues with match data; performance from appearances; club Elo; missing values handled with fill + flag. |
