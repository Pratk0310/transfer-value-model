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
| 2 | Summer 2026 fees from Wikipedia (all 5 leagues) | 🔄 In progress | `notebooks/02_wikipedia_fees.ipynb`, `src/download_club_pages.py` |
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

### La Liga, Serie A, Bundesliga, Ligue 1 🔄
- **Finding:** the Spanish, German and French transfer lists have **no fees** (squad-style "Player (from Club)"). The Italian list has fees in theory, but only **6 disclosed** in-window (302 undisclosed, 319 loans).
- **Decision (8 Dec):** hybrid scope covering all 5 leagues. Premier League from the England list; the other four from **club season pages** (76 clubs). Coverage gaps reported honestly.
- Club page coverage varies: e.g. Barcelona and Dortmund list fees; Marseille's incoming table was empty.
- Known issues to handle:
  - European decimal commas ("€16,4m" must read 16.4, not 164).
  - Name aliases: Italian list says "Milan" / "Inter"; season pages say "AC Milan" / "Inter Milan".
  - Fees with variables, e.g. "€70M plus €10M in variables". Decision on add-ons pending.
  - Deals between two top 5 clubs appear on both clubs' pages, so de-duplication is needed.
  - Moves out of England into other leagues (Gordon, Rodri → Barcelona) must not be double-counted.
  - One malformed row on the Italian page (Ervin Bashi; date cell shifted).

---

## Open questions / to do
- [ ] Add-ons: base fee only, or base + variables? (Affects e.g. Barcelona's signings.)
- [ ] Stale-valuation rule for fast-rising young players.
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
| 8 Dec 2026 | JOIN; 2025 validation; 2026 coverage gap; player snapshot; England fees scraped and cleaned; club lists; scope decision for other leagues; download script for club pages |
