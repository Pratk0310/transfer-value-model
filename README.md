# What's a footballer really worth?
### Price vs evidence in the summer 2026 transfer window (Europe's top five leagues)

**Author:** Pratik Das · **Status:** analysis complete; 2026/27 follow-up after the winter break

A model estimates each player's **fair value**: what his previous season justifies, from minutes, output, age, club strength and league. Comparing that with the **fee actually paid** shows how much clubs pay for things the numbers can't show yet: potential, scarcity, a league's wealth.

![The Premier League pays 75% more than the numbers say](outputs/figures/post_1_league_premium.png)

---

## Key findings
- **Premier League clubs paid a median 1.75× fair value** for their summer 2026 signings. Ligue 1 paid 1.17×, Serie A 1.11×, the Bundesliga 0.98× and La Liga 0.70×.
- **25 deals sat far above their league's usual premium and 33 far below.** The premiums are mostly young players bought for potential. Many of the "discounts" have a contract explanation rather than clever scouting: **14 of the 33** were loan players already at the buying club, with a price often agreed a year earlier.
- **A backtest on summer 2025 overturned the obvious headline.** The same method, run a year earlier, flagged deals as "overpaid". Those players then played the most (53% of league minutes vs 46% for others) and were worth **1.28× their fee** a year later. So the gap is labelled *premium over evidence*, not *overpaid*.
- **The model:** XGBoost on 6,546 players reaches test R² 0.91 with a median error of 30.6%, against 0.84 and 41.5% for a linear regression. Removing players with misleading data did more for accuracy than any model setting.

| | |
|---|---|
| ![Who paid for potential](outputs/figures/post_2_fee_vs_evidence.png) | ![Backtest](outputs/figures/post_3_backtest.png) |

---

## Data and credits
- **[transfermarkt-datasets](https://github.com/dcaribou/transfermarkt-datasets)** (DuckDB build): player profiles, market valuations, appearances, clubs, games and transfers up to 6 July 2026. Original data © Transfermarkt. Transfermarkt itself is not scraped, as its terms prohibit automated access.
- **Wikipedia** transfer lists and 2026–27 club season pages: the summer 2026 fees (662 signings, 304 disclosed fees, €5.98bn). Downloaded once with a descriptive User-Agent and 1-second pauses, then parsed offline. Content under CC BY-SA.
- **Club strength:** our own Elo ratings, calculated from 79,389 match results (2012 to June 2026). They correlate at about 0.92 with [Club Elo](http://clubelo.com) on three check dates.
- **Fonts:** Barlow and Barlow Condensed, SIL Open Font License (`assets/fonts/OFL.txt`).

---

## Method

| Step | What happens | Where |
|---|---|---|
| 1. Data | Load the DuckDB file; latest valuation per player as of 14 June 2026 (before the window) | `notebooks/01_data_load.ipynb` |
| 2. Fees | Scrape and clean summer 2026 fees from Wikipedia: £/€ conversion, loans and loan returns separated, player IDs linked | `notebooks/02_wikipedia_fees.ipynb`, `src/download_club_pages.py`, `src/wiki_fees.py`, `src/build_summer_fees.py` |
| 3. Club strength | Elo ratings from match results, validated against Club Elo | `src/club_elo.py`, `src/build_club_strength.py` |
| 4. EDA | Fee distributions, age curve, the premium over Transfermarkt by league, position and contract | `notebooks/04_eda.ipynb` |
| 5. Features | Minutes share, goals + assists per 90, Champions/Europa League games, previous-season minutes, club Elo, age, contract, league, position; missing values filled and flagged | `notebooks/05_features.ipynb`, `src/features.py` |
| 6. Models | Linear (hedonic) regression baseline → XGBoost with early stopping → SHAP explanations → out-of-fold fair values for every player | `notebooks/06_models.ipynb`, `src/model.py` |
| 7. Valuation | Fee ÷ fair value; each deal judged against its league's going rate, with a margin set by how much the model normally disagrees with Transfermarkt (10th–90th percentile: 0.52–1.96×) | `notebooks/07_valuation.ipynb` |
| 8. Backtest | Whole pipeline rebuilt for 14 June 2025, without features that leak future information; outcomes for summer 2025 signings in 2025/26 | `notebooks/08_backtest.ipynb` |
| 9. Charts | Analysis charts and the LinkedIn carousel in a shared house style | `notebooks/09_charts.ipynb`, `notebooks/10_infographics.ipynb`, `src/infographic.py` |

A full step-by-step record of every decision, bug and number is in [`docs/project_log.md`](docs/project_log.md).

---

## Limitations
- **The model predicts an opinion.** Transfermarkt values are community estimates, so "fair value" means what the market would typically pay for this profile on the evidence, not an absolute truth. The typical error is about 30%, which is why only deals far outside the normal range are flagged.
- **It can't see injuries, potential, contract details or wages.** A player injured for a season looks like a squad player; a teenager with few minutes has little evidence behind his value.
- **Fair value is measured at the player's old club.** A move to a richer league raises a player's value by itself; comparing each deal with its own league's going rate handles this only partly.
- **Look-ahead bias:** the dataset's contract dates and international caps are a mid-2026 snapshot. The backtest drops them; the 2026 analysis may include a few contracts signed after 14 June.
- **Coverage:** 96 of the 304 disclosed fees have no fair value: the seller was outside the 14 leagues with match data (e.g. Brazil, Austria, Saudi Arabia), in a second tier in 2025/26, or the player couldn't be matched. They cover 11% of disclosed spend.
- **Different fee sources:** 2026 fees come from Wikipedia, 2025 fees from Transfermarkt's transfer records.
- **Value a year later** partly reflects Transfermarkt anchoring on the fee paid, so playing time is the cleaner backtest outcome.

---

## How to run it
```bash
conda create -n football python=3.12 -y
conda activate football
pip install -r requirements.txt
```
1. Download the DuckDB build of [transfermarkt-datasets](https://github.com/dcaribou/transfermarkt-datasets) (see its README) and save it as `data/raw/transfermarkt-datasets.duckdb`.
2. Build the fees and club strength: `python src/download_club_pages.py`, `python src/build_summer_fees.py`, `python src/build_club_strength.py`.
3. Run the notebooks in order, from `01_data_load.ipynb` to `10_infographics.ipynb`.

## Project structure
```
transfer-value-model/
├── assets/fonts/       # Barlow fonts for the charts (OFL)
├── data/
│   ├── raw/            # downloaded data (not on GitHub)
│   └── processed/      # cleaned tables and model outputs (not on GitHub)
├── docs/               # project log
├── notebooks/          # numbered analysis notebooks
├── outputs/figures/    # charts and the LinkedIn carousel
├── src/                # scraping, Elo, feature and model functions, chart style
├── requirements.txt
└── README.md
```
