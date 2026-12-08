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
| 3 | 2026–27 performance up to the winter break (Understat) | ⏳ To do | |
| 4 | EDA | ⏳ To do | |
| 5 | Feature engineering | ⏳ To do | |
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
| Understat | 2026–27 player performance (xG, xA, minutes…) | Stage 3 |

Transfermarkt itself is **not** scraped: its terms prohibit automated access.
FBref was ruled out for advanced stats: it lost its Opta advanced data in January 2026.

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
- **676 signings** by top 5 clubs; **315 with a disclosed fee**, totalling **€6.03bn** (base fees).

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

## Open questions / to do
- [x] Add-ons: base fee is the main figure; total (with add-ons) kept alongside (decided 8 Dec).
- [ ] Stale-valuation rule for fast-rising young players.
- [ ] Some players' "club before" in the dataset is a loan club (e.g. Palestra at Cagliari, owned by Atalanta). Fine for features, but worth noting in EDA.
- [ ] Cut-off date for 2026–27 performance data (proposed: 31 Dec 2026, same for all leagues).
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
