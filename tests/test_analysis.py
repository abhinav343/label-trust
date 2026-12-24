import numpy as np
import pandas as pd
import pytest
from label_trust.analysis import cumulative_incidence, evidence_ratio
from label_trust.predict import night_rows, split_by_date


def test_ratio_is_one_when_the_label_says_nothing():
    same = np.array([True] * 80 + [False] * 20)
    ratio, low, high = evidence_ratio(same, same)
    assert ratio == pytest.approx(1.0)
    assert low < 1 < high


def test_ratio_when_the_label_is_informative():
    ratio, low, high = evidence_ratio(np.array([True] * 90 + [False] * 10),
                                      np.array([True] * 30 + [False] * 70))
    assert ratio == pytest.approx(3.0, abs=0.1)
    assert low > 1


def test_range_is_honest_when_everyone_has_the_label():
    # 12 out of 12 does not prove that the true share is 100%.
    ratio, low, high = evidence_ratio(np.array([True] * 12), np.array([True] * 37))
    assert low < 0.95 < 1 < high


def test_incidence_without_unfinished_objects_is_a_plain_share():
    curve = cumulative_incidence([2, 2, 3, 4], ["mind", "update", "mind", "mind"])
    assert curve.loc[2, "mind"] == pytest.approx(0.25)
    assert curve.loc[2, "update"] == pytest.approx(0.25)
    assert curve.loc[4, "mind"] == pytest.approx(0.75)


def test_incidence_counts_unfinished_objects_only_while_seen():
    # Night 2: 1 of 4 ends. One object is last seen on night 2. Night 3: 1 of 2 ends.
    curve = cumulative_incidence([2, 2, 3, 3], ["mind", None, "mind", None])
    assert curve.loc[2, "mind"] == pytest.approx(0.25)
    assert curve.loc[3, "mind"] == pytest.approx(0.25 + 0.75 * 0.5)
    assert curve["at_risk"].tolist() == [4, 4, 2]


def nights(object_id, labels, start=100, versions=None):
    n = len(labels)
    return pd.DataFrame({
        "object_id": object_id, "night": range(start, start + n), "mjd": np.arange(start, start + n) + 0.6,
        "band": "i", "flux_njy": 1000.0, "snr": 10.0, "science_version": versions or ["9.5.0"] * n,
        "cats_score": np.linspace(0.9, 0.5, n), "snn_score": 0.8, "is_sn_like": labels,
        "night_number": range(1, n + 1), "days_since_first": range(n), "ra": 1.0, "dec": 2.0,
    })


def test_rows_stop_when_the_label_changes():
    rows = night_rows(nights("a", [True, True, False, True]))
    assert rows["night_number"].tolist() == [1, 2]
    assert rows["ends_next"].tolist() == [False, True]


def test_software_updates_are_not_predicted():
    rows = night_rows(nights("a", [True, True, False], versions=["1", "1", "2"]))
    assert rows["night_number"].tolist() == [1]


def test_inputs_do_not_see_the_future():
    short = night_rows(nights("a", [True, True, True]))
    full = nights("a", [True, True, True, False])
    full.loc[3, ["cats_score", "flux_njy"]] = [0.01, 9e9]
    full.loc[:2, "cats_score"] = nights("a", [True, True, True])["cats_score"]
    longer = night_rows(full)
    inputs = [c for c in short.columns if c not in ("ends_next", "next_night")]
    pd.testing.assert_frame_equal(short[inputs], longer[inputs].iloc[:len(short)])


def test_split_keeps_objects_and_dates_apart():
    rows = pd.concat([night_rows(nights(str(i), [True] * 6, start=100 + 3 * i)) for i in range(20)],
                     ignore_index=True)
    train, test = split_by_date(rows)
    assert len(train) and len(test)
    assert train["next_night"].max() < test["night"].min()
    assert not set(train["object_id"]) & set(test["object_id"])
