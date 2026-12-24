"""The two questions: what a label is worth, and how long a wrong one lasts."""

import numpy as np
import pandas as pd

RESAMPLES = 2000
REASONS = ("mind", "update")

RULES = {
    "CATS says supernova-like": lambda t: t["is_sn_like"],
    "SuperNNova score 0.5 or more": lambda t: t["snn_score"] >= 0.5,
    "Both, at Fink's cuts": lambda t: (
        t["is_sn_like"] & (t["cats_score"] >= 0.9) & (t["snn_score"] >= 0.7)),
}


def evidence_ratio(real: np.ndarray, other: np.ndarray, seed: int = 0):
    """Share of real objects with the label over the share of others with it.

    Half a count is added to each side, so an empty group cannot divide by zero.
    Returns the ratio and its 95% range from resampling objects.
    """
    def ratio(hits_real, hits_other):
        return ((hits_real + 0.5) / (len(real) + 1)) / ((hits_other + 0.5) / (len(other) + 1))

    rng = np.random.default_rng(seed)
    # Resampling yes/no outcomes with replacement is a binomial draw.
    draws = ratio(rng.binomial(len(real), np.mean(real), RESAMPLES),
                  rng.binomial(len(other), np.mean(other), RESAMPLES))
    low, high = np.percentile(draws, [2.5, 97.5])
    return float(ratio(np.sum(real), np.sum(other))), float(low), float(high)


def cumulative_incidence(last_night, reason) -> pd.DataFrame:
    """Share of labels ended by each reason after each night (Aalen-Johansen).

    `last_night` is the night the label ended, or the last night seen if it has
    not ended, in which case `reason` is None.
    """
    last_night = np.asarray(last_night)
    reason = np.asarray(reason, dtype=object)
    standing, ended = 1.0, dict.fromkeys(REASONS, 0.0)
    rows = []
    for night in range(1, int(last_night.max()) + 1):
        at_risk = int((last_night >= night).sum())
        now = last_night == night
        ends = {r: int((now & (reason == r)).sum()) for r in REASONS}
        for r in REASONS:
            ended[r] += standing * ends[r] / at_risk
        standing *= 1 - sum(ends.values()) / at_risk
        rows.append({"night": night, "at_risk": at_risk, **ended})
    return pd.DataFrame(rows).set_index("night")


def label_endings(history: pd.DataFrame) -> pd.DataFrame:
    """Turn the mart's outcomes into inputs for `cumulative_incidence`."""
    started = history[history["first_is_sn_like"]].copy()
    names = {"changed its mind": "mind", "software update": "update"}
    started["reason"] = started["outcome"].map(names).astype(object)
    started["reason"] = started["reason"].where(started["reason"].notna(), None)
    started["last_night"] = started["end_night_number"].fillna(started["nights"]).astype(int)
    return started


def incidence_with_range(endings: pd.DataFrame, nights: int, seed: int = 0) -> pd.DataFrame:
    """Curve up to `nights`, with 95% ranges from resampling objects."""
    times, reasons = endings["last_night"].to_numpy(), endings["reason"].to_numpy(object)

    def curve(index):
        return cumulative_incidence(times[index], reasons[index]).reindex(
            range(1, nights + 1)).ffill()

    rng = np.random.default_rng(seed)
    result = curve(np.arange(len(times)))
    draws = [curve(rng.integers(0, len(times), len(times))) for _ in range(400)]
    for r in REASONS:
        stack = np.stack([d[r].to_numpy() for d in draws])
        result[f"{r}_low"], result[f"{r}_high"] = np.percentile(stack, [2.5, 97.5], axis=0)
    result["at_risk"] = [int((times >= n).sum()) for n in result.index]
    return result


def evidence_table(nights: pd.DataFrame, on_nights=(1, 2, 3, 5), smallest=12) -> pd.DataFrame:
    """Evidence ratio for each rule, night, comparison group and brightness band."""
    bands = {"all": (-np.inf, np.inf), "20 to 21.5": (20, 21.5), "21.5 to 23": (21.5, 23)}
    rows = []
    for rule, test in RULES.items():
        for night in on_nights:
            tonight = nights[nights["night_number"] == night]
            for band, (bright, faint) in bands.items():
                inside = tonight[tonight["first_mag"].between(bright, faint, inclusive="left")]
                real = test(inside[inside["kind"] == "supernova"]).to_numpy(bool)
                for kind in ("quasar", "star"):
                    other = test(inside[inside["kind"] == kind]).to_numpy(bool)
                    row = {"rule": rule, "night": night, "brightness": band, "compared_with": kind,
                           "supernovae": len(real), "supernovae_yes": int(real.sum()),
                           "others": len(other), "others_yes": int(other.sum())}
                    if min(len(real), len(other)) >= smallest:
                        row["ratio"], row["low"], row["high"] = evidence_ratio(real, other)
                    rows.append(row)
    return pd.DataFrame(rows)
