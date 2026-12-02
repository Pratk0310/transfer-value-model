conda create -n football python=3.12 -y# What's a footballer really worth?
### Modelling fair transfer value for the summer 2026 window (top 5 European leagues)

**Author:** Pratik Das
**Status:** In progress, Stage 0 (setup)

---

## The question
Clubs in the top 5 European leagues spent heavily in the summer 2026 window. This project asks:

1. **What drives a player's market value?** How much do age, league, position, output, minutes and contract length move the price?
2. **Which summer 2026 signings were overpaid, and which were bargains?** For each signing, the model estimates a *fair value* from information available at the time of the transfer, then compares it with the fee actually paid.

## Data
- **Main source:** [`transfermarkt-datasets`](https://github.com/dcaribou/transfermarkt-datasets), an open, weekly-refreshed dataset built from Transfermarkt data (players, market valuations, transfers, appearances, clubs). Original data © Transfermarkt.
- **Cross-check:** summer 2026 transfer lists from Wikipedia, collected with `requests` and `pandas.read_html`, used to validate fees.

## Method
| Stage | What happens | Notebook |
|---|---|---|
| 1. Data | Load the DuckDB file, filter to the top 5 leagues | `01_data_load.ipynb` |
| 2. Cleaning | Parse fees, separate loans and free transfers, join pre-transfer stats | `02_cleaning.ipynb` |
| 3. EDA | Fee distributions (KDE), age–value curve, league premium | `03_eda.ipynb` |
| 4. Features | Age, position, minutes share, G+A per 90, contract left, league, value trend | `04_features.ipynb` |
| 5. Models | OLS hedonic regression (baseline) → XGBoost with cross-validation, SHAP | `05_model.ipynb` |
| 6. Valuation | Fair value vs fee paid → overpaid and bargain rankings | `06_valuation.ipynb` |

## Project structure
```
transfer-value-model/
├── data/
│   ├── raw/            # downloaded data (not uploaded to GitHub)
│   └── processed/      # cleaned tables (not uploaded to GitHub)
├── notebooks/          # numbered analysis notebooks
├── src/                # reusable Python functions
├── outputs/figures/    # charts used in the README and the LinkedIn post
├── requirements.txt
└── README.md
```

## How to run it
```bash
conda create -n football python=3.12 -y
conda activate football
pip install -r requirements.txt
```
Then open the notebooks in order, starting with `notebooks/00_setup_check.ipynb`.

## Caveats
- The model learns from Transfermarkt's crowd-sourced valuations, so "fair value" means *what the market would typically pay for this profile*, not an absolute truth.
- Reported fees can include add-ons, and wages are not included.
- Only information available before each transfer is used as model input, to avoid look-ahead bias.
