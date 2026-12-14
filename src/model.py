"""Out-of-fold fair values with XGBoost."""
import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.model_selection import KFold, train_test_split

PARAMS = dict(n_estimators=3000, learning_rate=0.03, max_depth=5, min_child_weight=5,
              subsample=0.8, colsample_bytree=0.8, enable_categorical=True,
              tree_method="hist", early_stopping_rounds=100, eval_metric="rmse")

CATEGORICAL = ["league", "pos_group", "foot"]


def oof_fair_values(df, features, n_splits=5, seed=42):
    X = df[features].copy()
    for col in CATEGORICAL:
        if col in X.columns:
            X[col] = X[col].astype("category")
    y = df["log_value"]

    oof = pd.Series(index=X.index, dtype=float)
    kf = KFold(n_splits=n_splits, shuffle=True, random_state=seed)
    for fold, (train_idx, hold_idx) in enumerate(kf.split(X), start=1):
        X_tr, y_tr = X.iloc[train_idx], y.iloc[train_idx]
        X_f, X_v, y_f, y_v = train_test_split(X_tr, y_tr, test_size=0.2, random_state=fold)
        m = xgb.XGBRegressor(**PARAMS)
        m.fit(X_f, y_f, eval_set=[(X_v, y_v)], verbose=False)
        oof.iloc[hold_idx] = m.predict(X.iloc[hold_idx])

    pct_error = np.abs(np.exp(oof - y) - 1)
    print("Median % error:", round(np.median(pct_error) * 100, 1), "%")
    return np.exp(oof)