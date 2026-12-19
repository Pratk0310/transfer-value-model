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
| 5 | Feature engineering | ✅ Done (13 Dec 2026; revised after Stage 6) | `notebooks/05_features.ipynb` → `data/processed/model_table_2026-06-14.parquet` |
| 6 | Models: OLS hedonic baseline → XGBoost → SHAP → out-of-fold fair values | ✅ Done (13 Dec 2026) | `notebooks/06_models.ipynb` → `data/processed/fair_values_2026-06-14.parquet` |
| 7 | Valuation: fair value vs fee → overpaid / bargain; backtest on summer 2025 | 🟡 Core done (13 Dec 2026); backtest done (14 Dec): "overpaid" label not supported → reframe; charts to do | `notebooks/07_valuation.ipynb` → `data/processed/valuation_summer_2026.parquet` |
| 8 | README, charts, LinkedIn carousel and post | 🟡 Core charts done (14 Dec 2026); write-up to do | `notebooks/09_charts.ipynb` → `outputs/figures/` |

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

### Revision after Stage 6 (13 Dec): two data fixes
Out-of-fold fair values (Stage 6) showed the model badly undervaluing two kinds of player. Both traced back to the data, not the model.
1. **Players at clubs that weren't in a tracked league in 2025/26.** The dataset's league field (`player_club_domestic_competition_id`) is stale for relegated clubs: Southampton, Ipswich, Swansea, Leicester, Bochum, Monza etc. still show their old top-flight league, but they played 2025/26 in a second tier we have no match data for. Their players had 0 league minutes and looked like non-players (e.g. Harwood-Bellis, Leif Davis: Transfermarkt value 6–8× the model's). **Fix:** keep only players whose current club played at least one tracked-league match between 1 Jul 2025 and 14 Jun 2026 (home or away, from the `games` table; `UNION` of both columns). 7,378 → **6,548** players (829 removed); players with 0 minutes fell from 1,076 to 432.
2. **Injured players** (e.g. Colwill and Maddison, both out for 2025/26 with knee injuries) look like squad players because the data has no injuries. **Partial fix:** new feature `minutes_prev` = total minutes in 2024/25 (1 Jul 2024 – 30 Jun 2025, all competitions; 0 if none). It helps, but a full season out still drags a player down, which is a stated limitation.

Revised output: **6,546 players × 16 features** (`minutes_prev` added), no missing values.

---

## Stage 6: Models (13 Dec 2026)

Notebook: `notebooks/06_models.ipynb` (written by Pratik). Output: `data/processed/fair_values_2026-06-14.parquet` (6,546 players: Transfermarkt value, model fair value, ratio).

### Set-up
- Same 80/20 train/test split for both models (`random_state=42`), so they're tested on identical players.
- Derived inputs: Champions League / Europa League / previous-season minutes ÷ 90 (`cl_games`, `el_games`, `prev_games`, in games-equivalents); club Elo ÷ 100 (`elo_100`), so coefficients read per 100 Elo points.
- Error measures, on euro values: **median % error** (typical miss, robust to outliers) and **share within 25%** of the Transfermarkt value; plus R² on log value.

### Model 1: linear regression (hedonic baseline, statsmodels formula)
`log_value ~ age + age² + years_left + contract_missing + minutes_share + ga_p90 + low_minutes + cl_games + el_games + elo_100 + caps + height + prev_games + C(league) + C(pos_group) + C(foot)`
- Coefficients on log value turn into % effects via (e^b − 1).
- First version (before the data fixes): value peaks at about age 24.5; +10 percentage points of minutes share ≈ +14%; +100 Elo ≈ +30%; each extra contract year ≈ +18%; each CL game ≈ +7%; vs the Belgian league, Premier League +222%, Serie A +100%, Ligue 1 +92%, Bundesliga +82%, La Liga +39%; goalkeepers −27%; height and preferred foot not significant ("unknown" foot −47% is a data-coverage effect: obscure players lack profile details).
- Results:

| | Train R² | Test R² | Median % error | Within 25% |
|---|---|---|---|---|
| Before data fixes | 0.803 | 0.801 | 46.0% | 27.3% |
| After data fixes | 0.827 | 0.837 | 41.5% | 30.7% |

### Model 2: XGBoost
- Same features (no age², since trees capture curves themselves); league, position and foot as `category` dtype (`enable_categorical=True`).
- Settings: learning rate 0.03, max depth 5, min child weight 5, 80% row and column subsampling, up to 3,000 trees with **early stopping** after 100 rounds without improvement on a validation set (20% of the training set) → about 820–840 trees.

| | Test R² | Median % error | Within 25% |
|---|---|---|---|
| Linear regression (final) | 0.84 | 41.5% | 30.7% |
| **XGBoost (final)** | **0.91** | **30.6%** | **41.8%** |
| XGBoost before data fixes | 0.87 | 36.7% | 35.3% |

Removing 829 players with misleading data improved both models more than any setting would have. Data quality before model choice.

### Explaining the model
- **Gain importance** (final): low_minutes 24.9%, club Elo 17.6, minutes share 12.5, league 10.4, CL games 9.1, age 5.7, years left 4.9, previous-season games 3.6. Gain is biased towards features used in early, big splits (low_minutes is a yes/no split that separates non-players first).
- **SHAP** (TreeExplainer, beeswarm on test players) measures each feature's actual push on each prediction: **league, minutes share and club Elo have the largest effects**; low_minutes drops to 8th. More minutes and a stronger club always raise value. **Age is lopsided:** older players are pushed down by up to about −2.2 in log terms (≈ −90%), while youth helps only moderately. **Champions League games only push up:** not playing in it costs nothing, but playing adds up to about +0.6 (≈ +80%). A linear model can't express one-sided effects like these.
- **Waterfall example** (first version): Lennart Karl, 18, a regular at Bayern: every feature pushes up → model €118m vs Transfermarkt €60m. Either the model overrates teenagers at elite clubs, or Transfermarkt raises young stars' values gradually: a caution for Stage 7. (In the final version the top predicted test player is Michael Olise: model €132m vs €150m.)

### Out-of-fold fair values (for every player)
- Test-set predictions only exist for 20% of players. To give **every** player an honest fair value, use **5-fold cross-validation**: split into 5 groups, train on 4, predict the 5th, rotate. Each player is valued by a model that never saw him. Early stopping inside each fold (650–1,073 trees).
- Median % error across all players: **35.3% → 32.1%** after the data fixes.
- `tm_vs_fair` = Transfermarkt value ÷ fair value (players worth ≥ €20m inspected):
  - **Transfermarkt far above the model:** Colwill (5.1×), Givairo Read, Affengruber, Luiz Henrique, Maddison, Jacquet, Víctor Muñoz, Franculino, Trafford, Kane (3.2×). Patterns: injured players (no injury data), backup goalkeepers with recent big fees (Trafford), stars past 30 (Kane: strong age penalty, while Transfermarkt keeps elite older players high).
  - **Model far above Transfermarkt:** Ernest Poku (0.45×), McKennie, Afonso Moreira, Lewis Miley, Pavlidis, Danso, Garnacho, Tavernier, Asencio, Mamadou Sarr (0.59×): regular starters at strong clubs.
- These are disagreements, not proof that Transfermarkt is wrong: the model only sees our 16 features. Model error (~30%) sets the margin needed before calling a fee an overpay or a bargain in Stage 7.

---

## Stage 7: Fee vs fair value (13 Dec 2026 →)

Notebook: `notebooks/07_valuation.ipynb` (written by Pratik). Outputs: `data/processed/valuation_summer_2026.parquet` (208 valued deals), `data/processed/signings_without_fair_value.csv` (96 deals not covered).

### Coverage
- 304 disclosed fees → **208 with a fair value, 89.2% of disclosed spend**.
- 96 without, for three reasons: (1) no player ID from Stage 2 name matching (e.g. Jaouen, Hackney, Azeez); (2) selling club outside the 14 tracked leagues (Palmeiras, Al-Ittihad, AIK, Salzburg, Grêmio, Real Salt Lake), including players on loan at such clubs in 2025/26 (Alajbegović, Rushworth); (3) selling club in a second tier in 2025/26 (Southampton, Leicester, Middlesbrough, Millwall), removed in the Stage 5 revision.
- Join detail: both tables had a `league` column (buyer's league vs player's league before the move), so the fair-value one was renamed `from_league` before merging.

### League premium (median fee ÷ ratio, by buying league)
| Buying league | Fee ÷ fair value | Fee ÷ Transfermarkt |
|---|---|---|
| Premier League | **1.75** | 1.35 |
| Ligue 1 | 1.17 | 0.97 |
| Serie A | 1.11 | 0.93 |
| Bundesliga | 0.98 | 0.86 |
| La Liga | 0.70 | 0.75 |

Why the PL premium is bigger against our fair value: fee ÷ fair = (fee ÷ TM) × (TM ÷ fair), so PL clubs buy players Transfermarkt already rates above our model (young players with potential). Also, fair value is the player's value **at his old club**; a move to a richer league raises value by itself.

### Margin: when is a deal "overpaid" or a "bargain"?
- The model is ~30% off on a typical player (it predicts an opinion, can't see injuries, potential, contracts or hype, and some features are rough), so small gaps mean nothing.
- Margin from how much Transfermarkt and our model normally disagree: for 80% of the 6,546 players, TM is **0.52–1.96×** fair value (10th–90th percentile). A deal is flagged only if it is outside that band.

### First verdict (fee ÷ fair value)
- 48 overpaid, 137 fair range, 23 bargains. **Premier League: 31 of 76 overpaid, 0 bargains**; other leagues 10–15% overpaid.
- But this mixes the league premium with individual deals.

### Adjusting for the league
- **Option A, rejected:** re-predict each player with the buyer's league and Elo. Tree models can't extrapolate: a Belgian-league star's minutes and G+A were treated as if produced in the PL (Tzolis → ~€120m). A model only knows situations in its training data, and it never sees a player change leagues.
- **Option B, used:** `vs_going_rate` = (fee ÷ fair) ÷ the buying league's median (fee ÷ fair). Judges each deal against what clubs in that league normally pay. Same 0.52 / 1.96 margins.
- Result: 25 overpaid, 33 bargains (PL 11 overpaid / 9 bargains).
- Biggest overpays (fees ≥ €20m): Brughmans (Liverpool), Trafford (Leeds), Rodri (Barcelona), Yirenkyi (Coventry), Víctor Muñoz (Liverpool), Nathaniel Brown (Bayern), Jacquet (Liverpool), Flemming (Ipswich), Cucurella (Real Madrid), Konstantelias (Dortmund).
- Biggest bargains by fee: Nicolas Jackson (Aston Villa), Hincapié (Arsenal), Struijk (Brighton), Ruggeri (Aston Villa), Álex Jiménez (Bournemouth), Chema Andrés (Brighton), Iroegbunam (Hull), El Khannouss (Stuttgart).

### Notes the model can't see
- **Loan-to-buy:** `already_at_buyer` = buyer name appears in the player's club at the snapshot (approximate string check: `"roma" in "as roma"`). **52% of first-verdict bargains vs 22% of fair-range deals vs 10% of overpays** were already at the buyer. Their price was often agreed a year earlier, as an option or obligation, when the player was worth less. Not scouting wins.
- **Loan to an elite club inflates fair value:** Nicolas Jackson was on loan at Bayern at the snapshot, so his fair value (€64m) reflects a Bayern context; Villa bought him from Chelsea.
- **Little first-team data:** under 25% of league minutes (Brughmans 0%, Trafford 11%), so fair value rests on little evidence; stale valuations for teenagers.
- Final notes table: overpaid 17 clean / 4 loan-to-buy / 4 little data; bargains 14 clean / 14 loan-to-buy / 5 little data.

### Backtest on summer 2025 (14 Dec 2026)
Notebook: `notebooks/08_backtest.ipynb` (written by Pratik). Output: `data/processed/backtest_summer_2025.parquet`.

**Refactoring.** The feature notebook became a function, `src/features.py → build_model_table(con, snapshot)`: season dates are derived from the snapshot (`snap.year - 1` etc.), and the Elo column is picked by date (`elo_{snapshot}`). The out-of-fold code became `src/model.py → oof_fair_values(df, features)`. Test: the function reproduces the saved 2026 table exactly (6,546/6,546 matched, max difference 0.0). June 2025 table: **5,951 players**.

**Look-ahead bias.** The `players` table is a mid-2026 snapshot, not a history: `contract_expiration_date` already shows contracts signed after June 2025 (including new contracts from the 2025 transfers themselves), and `international_caps` includes 2025/26 caps. The backtest model therefore drops `years_left`, `contract_missing` and `international_caps`. Cost: out-of-fold median error 32.7% for both 2025 and 2026 with the reduced features (vs ~32% with all features). The same issue affects the 2026 analysis slightly (dataset runs to 6 Jul 2026, so deals completed before then may show new contracts): a stated limitation.

**Signings.** Fees from the dataset's `transfers` table (Transfermarkt fees; a different source from the Wikipedia fees used for 2026). Paid moves dated 1 Jun – 10 Sep 2025 (the window opened early for the Club World Cup) into clubs that played a top-5 league match in 2025/26 → **478 moves**, **340 with a fair value**. Same method as Stage 7: margins 0.52–1.99, verdict vs each league's going rate → 227 fair range, 60 bargains, 53 overpaid.

**Outcomes in 2025/26** (medians):

| Verdict | Fee | League playing time | TM value Jun 2026 ÷ fee |
|---|---|---|---|
| Bargain | €2.5m | 49% | 1.80× |
| Fair range | €13.5m | 47% | 0.97× |
| Overpaid | €16.0m | 51% | 1.33× |

Fees ≥ €10m only: bargain (8 deals) 36% / 1.49×; fair range (143) 46% / 0.95×; overpaid (38) **53% / 1.28×**.

**Conclusion: the "overpaid" label is not supported.** Players the method would have called overpaid in summer 2025 played at least as much as others and were valued above their fee a year later. The "overpaid" lists are dominated by young players bought for potential; the model judges past evidence, clubs pay for the future, and in 2025 the clubs were mostly right. Caveat: Transfermarkt tends to move values towards the fee after a transfer (anchoring), so value ÷ fee is partly mechanical; playing time is the cleaner outcome, and it shows no penalty either.

**Reframing for the post (decided by Pratik, 14 Dec):** "price vs evidence". Fair value = what a player's past numbers justify; the gap = what clubs pay for what the numbers can't show yet (potential, scarcity, league wealth). Labels become "premium over evidence" / "discount to evidence" instead of "overpaid" / "bargain".

---

## Stage 8: Charts and write-up (14 Dec 2026 →)

Notebook: `notebooks/09_charts.ipynb` (charts 1–2 written by Pratik; chart 3 added by Claude at Pratik's request). Outputs in `outputs/figures/`.

### Design rules used
- The title states the finding, not the topic.
- One colour per meaning; a legend only when there is more than one series.
- Values labelled directly on bars; recessive axes and gridlines; a dashed reference line where "1.0" has a meaning.
- Colourblind-safe palette: blue `#257de0`, orange `#f47230`, grey `#b5b5b5`; text `#191919` / `#666666`.
- Two measures on different scales → two panels side by side, never two y-axes.
- Show n where a group is small.

### Charts
1. `fig1_league_premium.png`: median fee ÷ fair value by buying league, horizontal bars, dashed line at 1.0. Title: "Premier League clubs pay 1.75× what players' numbers justify".
2. `fig2_fee_vs_evidence.png`: log–log scatter of fee vs fair value for 208 deals, diagonal = fee equals fair value, coloured by verdict vs the league's going rate (premium / within usual range / discount), 8 names labelled with leader lines (manual positions). Subtitle explains that colour compares with the league's going rate, not the diagonal.
3. `fig3_backtest.png`: summer 2025 signings with fees ≥ €10m, two panels (league minutes 2025/26; value a year later ÷ fee) by verdict, with n per group (8 / 143 / 38). Title: "Backtest: summer 2025's 'premium' signings played the most and held their value".

### Infographic redesign for LinkedIn (14 Dec 2026, made by Claude at Pratik's request)
The first versions looked like default matplotlib output, so the three charts were redesigned as a 3-page carousel.
- `src/infographic.py`: house style. Warm off-white page `#F5F1E8`, ink `#1B1B1B`, muted `#8A8578`, neutral `#C4BCAA`, accent orange `#E4572E` (the story: Premier League / paid for potential), blue `#2E5EAA` (paid less than the numbers). `page()` draws a 4:5 page (1080 × 1350 px, LinkedIn portrait) with a kicker, a condensed headline that states the finding, a subtitle, and a footer with sources, "PRATIK DAS" and the page number.
- Fonts: Barlow and Barlow Condensed in `assets/fonts/` (SIL Open Font License, `OFL.txt`), loaded with `FontProperties(fname=...)` so the notebook works on any machine.
- `notebooks/10_infographics.ipynb` → `outputs/figures/post_1_league_premium.png`, `post_2_fee_vs_evidence.png`, `post_3_backtest.png`.
  1. "The Premier League pays 75% more than the numbers say": bars with league names above, big numbers, deal counts, dashed fair-price line.
  2. "Who paid for potential, and who got a discount": scatter with in-chart zone labels instead of a legend; 5 named players with fee and fair value.
  3. "Last summer, the 'expensive' signings were worth it": scoreboard of the backtest (minutes, value ÷ fee) with a one-line takeaway.
- The original `09_charts.ipynb` is kept unchanged.

---

## Act 3: 2026/27 so far, "has the evidence caught up with the price?" (16 Dec 2026 →)

Notebook: `notebooks/11_act3_winter.ipynb` (Pratik). Also made on 16 Dec: README rewritten; `docs/pipeline.html` (full walkthrough of every cell and script); duplicate Cells 14–16 removed from `05_features`.

### Plan
Keep the trained rule *season evidence → value* and feed it each signing's 2026/27 evidence at the winter break → "fair value now", compared with the fee and with the June fair value. Transfermarkt's actual December values can't be used (dataset paused; Transfermarkt can't be scraped).

### Data source decision
- **Match-rating sites rejected:** FotMob's terms prohibit scraping; Flashscore similar; ratings are black boxes; and the model can only use features it was trained on.
- **premierleague.com rejected:** terms allow private/personal use only and forbid reproducing/re-utilising material or building a database from it; Premier League only.
- **FBref chosen:** basic stats (minutes, starts, goals, assists) for all five leagues. FBref lost its advanced (Opta) stats in Jan 2026; basic stats remain. Bot limit: max 10 requests/minute.
- Scripted downloads got **403** (blocked), so the 4 pages were saved by hand in the browser. "Webpage, HTML only" missed the JavaScript-filled player table; **"Webpage, Complete"** worked. Files: `data/raw/fbref/{big5_players, big5_squads, ucl_players, uel_players}_2026-12-16.html`.
- Parsing: remove HTML comment markers (FBref hides tables in comments), flatten two-row headers (`col[1]`), drop duplicate column names and repeated header rows, `pd.to_numeric`, strip country prefixes from club names (`^[a-z]{2,3} `). Rows: Big 5 2,377 players; Champions League 797; Europa League 830; 96 clubs.

### Matching to the signings
- Key = normalised name + **birth year** (two different "Nicolás González" on FBref). Five manual aliases (e.g. "Kos Karetsas", "Emanuel Emegha", "Kostas Tzolakis", "Hamed Junior Traorè", "Nicolás González").
- Minutes, goals, assists summed across a player's rows (moves inside the top five, e.g. Enzo Fernández 26 min Chelsea + 904 min Man City); current club = club with most minutes.
- **194 of 208** valued signings found. 14 not in FBref's top-five list (e.g. Brughmans, Rulli, Morata, Kamiński): no top-five league minutes or moved out. Treatment to decide.
- Several players moved again after their signing (Openda → Lyon, Álex Jiménez → Fiorentina, Nobel Mendy → Hull, Boulaye Dia → Rennes): flag in the analysis.

### Status of each signing (17 Dec)
FBref only lists players with at least one top-five league minute, so the 14 missing really have 0 minutes (bench, injured, too young, or loaned outside the top five). Each signing gets a status: **at buyer 188**, **no league minutes 14**, **moved on 6** (sold or loaned again: Openda, Álex Jiménez, Medina's Marseille deal, Fabbian, Hamed Traoré, Nobel Mendy). Rows are matched to the buyer with `match_club_name` (aliases "Gladbach", "Paris SG"); minutes, goals and assists are summed over a player's rows.

**Fix:** `TODAY` is now fixed to the date the pages were saved (`"2026-12-16"`), not `date.today()`: after midnight the notebook looked for files dated the 17th. Data date ≠ run date.

### Features at the winter break (188 at buyer)
- `minutes_share` = top-five league minutes ÷ (games the buying club has played × 90), from the squads table.
- `ga_p90`, `low_minutes`: same rules as Stage 5 (under 450 minutes → flag + position median).
- European games scaled to an 8-game league phase: minutes ÷ 90 × 8 ÷ club's games so far (club games = most-used player's matches).
- `league` and `elo_100` = the **buying** club's; `elo_100` uses the **December Elo** from notebook 12 (until 20 Dec it used June Elo); `prev_games` = 2025/26 minutes; age at the cutoff.
- Feature list = backtest list (no contract/caps: contracts in the dataset stop in July).

### Model
XGBoost trained on the 6,339 players of the June 2026 table **excluding all summer signings**, so both predictions for each signing come from a model that never saw him (**582 trees** on Pratik's machine after the 20 Dec fixes; small differences between machines are normal with random subsampling). Each signing predicted twice: June features → `fair_june_m`; December features → `fair_now_m`.

Median fee ÷ fair value, June → now (Pratik's run, December Elo): Premier League 1.76 → **1.34**; Ligue 1 1.17 → 0.56; Bundesliga 1.04 → 0.74; Serie A 1.09 → 1.02; La Liga 0.88 → 0.77. (With June Elo on 17 Dec: 1.25 / 0.64 / 0.76 / 1.09 / 0.72.) Fair value rises partly **just by moving** (league and club strength change), so *fair now vs fair June* mixes the move and performance; *fee vs fair now* is the clean test (both describe the player at his new club).

### Winter verdict (same 1.96 margin as Stage 7)
| June verdict | At buyer | Evidence caught up (fee ≤ fair now) | Within range | Still far above (> 1.96×) |
|---|---|---|---|---|
| Premium over evidence | 22 | 7 (32%) | 8 | 7 (32%) |
| Fair range | 141 | 64 (45%) | 44 | 33 (23%) |
| Discount | 25 | 22 (88%) | 3 | 0 |
| All | 188 | 93 (49%) | 55 | 40 |

(Final baseline of 20 Dec: December Elo + fixed row order. The 17 Dec run with June Elo had 91 / 64 / 33, and 9 of 22 premium deals caught up.)

Paying for potential is a higher-variance bet, not simply a mistake. Caught up: Jacquet (fair €11m → €67m; 97% of minutes; fee €64m), Víctor Muñoz (€9m → €54m), Zion Suzuki, Sean Steur; big fees caught up: Manzambi (fair now €125m), Godts, Nicolas Jackson, Ferran Torres, Vušković, Gordon. **Nathaniel Brown** dropped from "caught up" to 1.04× (within range) once Bayern's Elo fall (−338) was used. Still far above: Sávio (Spurs, €88m, 26% of minutes, 4.4×), Rodri (Barcelona, 30, 4.0×), Quenda, Baleba (Man United, 17% of minutes, 3.3×), Mateus Fernandes and Tonali (Spurs, ~3×: regulars but few goals + assists), Lacroix, Gonçalo Ramos.

**Limitation:** goals + assists is the only quality measure, so midfielders whose value is control, pressing or progression (Tonali, Fernandes) are undervalued; xG/passing data would help (lost from FBref in Jan 2026; Understat still down).

Outputs: `data/processed/act3_winter_2026-12-16.parquet`, `act3_not_at_buyer_2026-12-16.csv`.

### Club strength at the winter break (notebook 12, 20 Dec)
Notebook: `notebooks/12_elo_winter.ipynb` (Pratik). Until now `elo_100` for December used each buyer's **June** rating, so a club's bad half-season (Bayern) didn't count.

- **Source: football-data.org API (v4).** Free plan after registration: 12 competitions incl. the top five leagues and the Champions League, scores slightly delayed, max 10 calls/minute. The Europa League is **not** in the free plan, so EL games don't update Elo (limitation).
- **API key handling:** stored as a Windows environment variable (`setx FOOTBALL_DATA_KEY ...`), read with `os.environ.get("FOOTBALL_DATA_KEY")`, sent in the `X-Auth-Token` header. Never typed in a notebook or the chat, so it can't reach GitHub. Checked: the saved JSON files contain no key.
- **Download:** `/competitions/{code}/matches?season=2026&status=FINISHED` for PL, PD, SA, BL1, FL1, CL; one JSON per competition in `data/raw/football_data/{code}_2026-12-20.json` (git-ignored); 7 s pause between calls. 822 finished matches (PL 154, LaLiga 164, Serie A 152, Bundesliga 118, Ligue 1 126, CL 108).
- **Team names → our clubs:** top-five teams matched within their own league to `top5_clubs_2026_27.csv` (start = June Elo, incl. imputed values for promoted clubs); other CL teams matched to `club_elo.parquet`. **Fuzzy matching was confidently wrong** ("RCD Espanyol de Barcelona" → Barcelona, "Sabah FK" → Başakşehir) and missed Rennes, Brest, AEK and Sporting → `FD_ALIASES` (8 names) and `NOT_IN_DATA` (Sabah, Slovan Bratislava). Lesson: print the whole mapping and check it by eye. 111 teams, 2 not in our data → start at the 20th percentile of the non-top-five CL clubs (1,743).
- **Update:** same formula and settings as `src/club_elo.py` (imported: `K`, `HOME_ADVANTAGE`, `EUROPE_WEIGHT`, `margin_multiplier`), continuing from the June ratings in date order; CL games weighted `EUROPE_WEIGHT`.
- **Biggest moves:** Bayern −338 (2,259 → 1,922), Stuttgart −180, Man United −164, Arsenal −158; Dortmund +231, Real Madrid +223, Barcelona +164, Lazio +155, Villarreal +140, Como +135.
- Output: `data/processed/club_elo_winter_2026-12-20.csv` (96 top-five clubs; all 71 buyers covered). Used in `11_act3_winter` Cell 6: `dec["elo_100"] = dec["buyer"].map(elo_now) / 100`.
- **Bug on the way:** the two new lines were first added as new cells at the end of the notebook, so Run All trained and predicted with June Elo and only changed `elo_100` afterwards. A notebook runs top to bottom: the change has to go where the value is used.

### Reproducibility fix (20 Dec)
Re-running the same notebook gave a different number of trees (574 → 665) with nothing changed. Cause: the first query in `src/features.py` had no `ORDER BY`, and DuckDB (which reads in parallel) doesn't promise a row order, so `train_test_split` picked a different 20% each time. Fix: `ORDER BY r.player_id` at the end of the query. Every run now gives the same split and model (582 trees). Backtest numbers (`08_backtest`) may shift slightly once if re-run, then stay fixed.

### Still to do
Carousel page 4 (dumbbell: fair June → fair now vs fee, 10 big names); after 31 Dec: save the FBref pages again and set `TODAY`; re-download football-data.org matches with a new `DATA_DATE`; update the Elo file name in `11_act3_winter` Cell 6; Run All in notebook 12, then 11.

---

## Open questions / to do
- [x] Add-ons: base fee is the main figure; total (with add-ons) kept alongside (decided 8 Dec).
- [ ] Stale-valuation rule for fast-rising young players.
- [ ] Some players' "club before" in the dataset is a loan club (e.g. Palestra at Cagliari, owned by Atalanta). Fine for features, but worth noting in EDA.
- [ ] Cut-off date for 2026–27 performance data (proposed: 31 Dec 2026, same for all leagues).
- [ ] Europa League games don't update Elo (not in football-data.org's free plan).
- [ ] Re-run `src/download_understat_clubelo.py` once Understat is back; then build the xG-based rating.
- [ ] If Understat stays down: fallback for 2026–27 performance from FBref basic stats (≤ 10 requests/minute allowed).
- [ ] January 2027 signings are out of scope (possible follow-up post).
- [x] Backtest the method on summer 2025 signings vs their 2025–26 performance (14 Dec: label not supported → reframe).
- [x] Post framing: "price vs evidence" (decided 14 Dec).
- [ ] Injuries aren't in the data: flag long-term injured players (e.g. Colwill, Maddison) when reading Stage 7 results.
- [ ] Signings from clubs outside the 14 tracked leagues (incl. relegated / second-tier clubs) have no fair value: list them separately in Stage 7.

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
| 13 Dec 2026 | Stage 6 done (notebook written by Pratik): linear regression (test R² 0.80) vs XGBoost (0.87); gain vs SHAP; out-of-fold fair values exposed stale-league and injury problems → removed 829 players at non-top-flight clubs, added previous-season minutes → XGBoost test R² 0.91, median error 30.6%; fair values saved for 6,546 players. |
| 13 Dec 2026 | Stage 7 core (notebook written by Pratik): 208 deals valued (89% of spend); league premium (PL 1.75× fair value); margin from the model's normal disagreement with Transfermarkt; verdict vs each league's going rate (tree-model counterfactual rejected: can't extrapolate across leagues); loan-to-buy and little-data notes. |
| 14 Dec 2026 | Backtest (notebook written by Pratik): refactored features and out-of-fold model into `src/features.py` and `src/model.py`; look-ahead bias (contracts, caps) removed; summer 2025: 340 valued deals; "overpaid" players played as much and were worth 1.3× their fee a year later → reframing proposed. |
| 14 Dec 2026 | Post framing decided ("price vs evidence"). Three core charts made (`09_charts.ipynb`): league premium, fee vs evidence scatter, backtest panels. |
| 16 Dec 2026 | README rewritten; `docs/pipeline.html` built; Act 3 started: FBref chosen (pages saved by hand after 403), parsed, 194 of 208 signings matched by name + birth year. |
| 17 Dec 2026 | Act 3 model done (notebook by Pratik): statuses, December features, model without the signings, fair value now; 91 of 188 signings' evidence has caught up with the fee; 9 of 22 premium deals. |
| 20 Dec 2026 | Notebook 12 (by Pratik): club Elo updated to the winter break from 822 football-data.org matches (Bayern −338, Dortmund +231); fuzzy club matches checked by eye and fixed with aliases. Act 3 now uses December Elo; `ORDER BY` added to `features.py` so runs are reproducible. Final baseline: 93 of 188 caught up; 7 of 22 premium deals; PL median fee ÷ fair now 1.34. |
