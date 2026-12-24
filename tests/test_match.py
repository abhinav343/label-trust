import pandas as pd
import pytest
from label_trust.match import decide, match_pairs


def table(*rows):
    base = {"ra": 35.0, "dec": 0.0, "band": "i", "mag": 21.0, "version": "9.5.0"}
    return pd.DataFrame([{**base, **row} for row in rows])


@pytest.mark.parametrize("change, pairs", [
    ({}, 1), ({"mag": 21.4}, 1), ({"mag": 21.6}, 0), ({"band": "r"}, 0),
    ({"version": "9.7.0"}, 0), ({"dec": 0.4}, 1), ({"dec": 0.6}, 0),
])
def test_pair_rules(change, pairs):
    sn, control = table({"object_id": "s"}), table({"object_id": "c", **change})
    assert len(match_pairs(sn, control, max_mag=0.5)) == pairs


def test_distance_allows_for_declination():
    sn = table({"object_id": "s", "dec": 60.0})
    control = table({"object_id": "c", "dec": 60.0, "ra": 35.8})
    assert len(match_pairs(sn, control, max_mag=0.5)) == 1


def test_distance_across_ra_zero():
    sn = table({"object_id": "s", "ra": 359.9})
    control = table({"object_id": "c", "ra": 0.1})
    assert len(match_pairs(sn, control, max_mag=0.5)) == 1


def test_finds_the_most_pairs():
    sn = table({"object_id": "s1", "mag": 21.0}, {"object_id": "s2", "mag": 21.6})
    controls = table({"object_id": "c1", "mag": 21.2}, {"object_id": "c2", "mag": 20.6})
    result = match_pairs(sn, controls, max_mag=0.5)
    assert set(zip(result["sn_id"], result["control_id"])) == {("s1", "c2"), ("s2", "c1")}


def test_no_controls():
    assert match_pairs(table({"object_id": "s"}), table({"object_id": "c"}).iloc[:0], 0.5).empty


@pytest.mark.parametrize("n, answer", [
    (0, "rethink"), (19, "rethink"), (20, "no-model"), (39, "no-model"), (40, "full"),
])
def test_decide(n, answer):
    assert decide(n) == answer
