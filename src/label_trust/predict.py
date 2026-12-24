"""Will tonight's false alarm still be standing at the next labelled night?"""

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

INPUTS = [
    "cats_score", "snn_score", "cats_since_first", "snn_since_first", "cats_step", "snn_step",
    "asinh_flux", "flux_since_first", "log_snr", "night_number", "days_since_first",
    "band_g", "band_r", "band_i", "band_z",
]
CHEAT_INPUTS = ["ra", "dec", "night"]


def night_rows(nights: pd.DataFrame) -> pd.DataFrame:
    """One row per night a label still stands and a next labelled night exists.

    Nights followed by a software update are left out: what ends the label then is
    Fink's release schedule, not the object.
    """
    t = nights.sort_values(["object_id", "night"], ignore_index=True).copy()
    group = t.groupby("object_id", sort=False)
    t["standing"] = t["is_sn_like"].astype(int).groupby(t["object_id"], sort=False).cummin() == 1
    t["asinh_flux"] = np.arcsinh(t["flux_njy"] / 100)
    t["log_snr"] = np.log(t["snr"].abs().clip(lower=0.1))
    for name, column in (("cats", "cats_score"), ("snn", "snn_score"), ("flux", "asinh_flux")):
        t[f"{name}_since_first"] = t[column] - t.groupby("object_id")[column].transform("first")
        t[f"{name}_step"] = t.groupby("object_id")[column].diff().fillna(0)
    for band in "griz":
        t[f"band_{band}"] = (t["band"] == band).astype(int)
    t["next_night"] = group["night"].shift(-1)
    next_label = group["is_sn_like"].shift(-1)
    same_version = group["science_version"].shift(-1) == t["science_version"]
    keep = t["standing"] & t["next_night"].notna() & same_version
    t["ends_next"] = next_label.eq(False)
    columns = list(dict.fromkeys(["object_id", "next_night", "ends_next", *INPUTS, *CHEAT_INPUTS]))
    return t.loc[keep, columns].reset_index(drop=True)


def split_by_date(rows: pd.DataFrame, share: float = 0.7):
    """Train on answers known before a date, test on other objects after it."""
    cut = rows["night"].quantile(share)
    train = rows[rows["next_night"] < cut]
    test = rows[(rows["night"] >= cut) & ~rows["object_id"].isin(train["object_id"])]
    return train, test


def _models():
    boost = dict(max_iter=150, learning_rate=0.05, max_leaf_nodes=8, min_samples_leaf=30,
                 l2_regularization=1.0, random_state=0)
    return {
        "logistic": (make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)), INPUTS),
        "boosted trees": (HistGradientBoostingClassifier(**boost), INPUTS),
        "cheat (sky and date)": (HistGradientBoostingClassifier(**boost), CHEAT_INPUTS),
    }


def evaluate(rows: pd.DataFrame, seed: int = 0) -> dict:
    """Fit once on the earlier dates and score once on the later ones."""
    train, test = split_by_date(rows)
    answer = test["ends_next"].to_numpy(int)
    guess = {"constant rate": np.full(len(test), train["ends_next"].mean())}
    for name, (model, columns) in _models().items():
        model.fit(train[columns], train["ends_next"].astype(int))
        guess[name] = model.predict_proba(test[columns])[:, 1]

    def loss(p):
        p = np.clip(p, 1e-6, 1 - 1e-6)
        return -(answer * np.log(p) + (1 - answer) * np.log(1 - p))

    # Nights of one object are not independent, so whole objects are resampled.
    objects = [np.flatnonzero(test["object_id"].to_numpy() == o) for o in test["object_id"].unique()]
    rng = np.random.default_rng(seed)
    samples = [np.concatenate([objects[i] for i in rng.integers(0, len(objects), len(objects))])
               for _ in range(1000)]

    def gain(better, worse):
        gap = loss(guess[worse]) - loss(guess[better])
        low, high = np.percentile([gap[s].mean() for s in samples], [2.5, 97.5])
        return {"gain": float(gap.mean()), "low": float(low), "high": float(high)}

    result = {
        "train": {"nights": len(train), "objects": train["object_id"].nunique(),
                  "ended": int(train["ends_next"].sum())},
        "test": {"nights": len(test), "objects": test["object_id"].nunique(), "ended": int(answer.sum())},
        "scores": {name: {"log_loss": float(log_loss(answer, np.clip(p, 1e-6, 1 - 1e-6), labels=[0, 1])),
                          "auc": float(roc_auc_score(answer, p)) if 0 < answer.sum() < len(answer) else None}
                   for name, p in guess.items()},
    }
    for name in ("logistic", "boosted trees"):
        versus = {w: gain(name, w) for w in ("constant rate", "cheat (sky and date)")}
        result["scores"][name]["versus"] = versus
        result["scores"][name]["success"] = all(v["low"] > 0 for v in versus.values())
        order = np.argsort(guess[name])
        result["scores"][name]["calibration"] = [
            {"predicted": float(guess[name][part].mean()), "happened": float(answer[part].mean()),
             "nights": len(part)} for part in np.array_split(order, 5)]
    return result
