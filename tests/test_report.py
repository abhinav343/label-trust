import json

import numpy as np
import pandas as pd
from label_trust.report import once, results


def made_up(objects=240, seed=3):
    """Quasars whose label ends more often when the score is low, and supernovae."""
    rng = np.random.default_rng(seed)
    history, nights = [], []
    for i in range(objects):
        kind = "supernova" if i % 6 == 0 else "quasar"
        start, length, end = int(rng.integers(0, 200)), 8, None
        for n in range(1, length + 1):
            score = float(rng.uniform(0.4, 1.0))
            nights.append({
                "object_id": str(i), "kind": kind, "night": 61000 + start + n, "mjd": 61000.6 + start + n,
                "band": "i", "flux_njy": 900.0, "snr": 9.0, "science_version": "9.5.0",
                "cats_score": score, "snn_score": 0.8, "is_sn_like": end is None, "night_number": n,
                "days_since_first": n - 1, "ra": 1.0, "dec": 2.0, "first_mag": 21.0,
                "cats_class": 11 if end is None else 22})
            if end is None and kind == "quasar" and score < 0.55 and n < length:
                end = n + 1
        history.append({
            "object_id": str(i), "kind": kind, "tns_name": None, "first_mjd": 61000.6 + start,
            "first_mag": 21.0, "first_version": "9.5.0", "nights": length, "days_followed": length - 1,
            "first_is_sn_like": True, "end_night_number": end, "end_days": end and end - 1,
            "outcome": "changed its mind" if end else "still sn-like"})
    return pd.DataFrame(history), pd.DataFrame(nights)


def test_results_answer_both_questions_and_survive_json():
    history, nights = made_up()
    out = results(history, nights, [{"day": "2026-12-24"}])
    again = json.loads(json.dumps(out, allow_nan=False))
    assert again["counts"]["supernova"]["objects"] == 40
    assert {row["compared_with"] for row in again["evidence"]} == {"quasar", "star"}
    assert again["duration"]["quasar"]["curve"][0]["at_risk"] == 200
    assert "star" not in again["duration"]  # none in the data, so nothing is shown
    assert again["prediction"]["scores"]["logistic"]["success"] is True


def test_example_is_chosen_by_rule_not_by_hand():
    history, nights = made_up()
    history.loc[history["object_id"] == "7", "nights"] = 99
    out = results(history, nights, [])
    assert out["example"]["object_id"] == "7"
    assert out["example"]["nights"][0]["is_sn_like"] is True


def test_too_little_data_gives_no_prediction():
    history, nights = made_up(objects=12)
    prediction = results(history, nights, [])["prediction"]
    assert prediction["ready"] is False
    assert prediction["changes_in_test"] < prediction["changes_needed"] == 20


def test_prediction_is_scored_only_once(tmp_path):
    history, nights = made_up()
    first = once(tmp_path, results(history, nights, []), "2026-12-24")
    later_history, later_nights = made_up(seed=4)
    later = once(tmp_path, results(later_history, later_nights, []), "2026-12-25")
    assert first["prediction"]["scored_on"] == "2026-12-24"
    assert later["prediction"] == first["prediction"]


def test_waiting_is_not_kept_as_the_answer(tmp_path):
    once(tmp_path, results(*made_up(objects=12), []), "2026-12-24")
    assert once(tmp_path, results(*made_up(), []), "2026-12-25")["prediction"]["ready"] is True


def test_no_scores_from_fink_are_published():
    # Fink gives no licence for the scores it adds, so only labels and counts go out.
    history, nights = made_up()
    night = results(history, nights, [])["example"]["nights"][0]
    assert set(night) == {"night_number", "days_since_first", "is_sn_like"}
