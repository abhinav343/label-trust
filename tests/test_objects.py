import pytest
from label_trust.objects import ab_mag, first_labelled, truth_kind


def alert(oid=170028510695916335, mjd=61350.0, **changes):
    row = {
        "r:diaObjectId": oid, "r:midpointMjdTai": mjd, "r:ra": 35.0, "r:dec": -5.0,
        "r:band": "i", "r:psfFlux": 1000.0, "f:clf_cats_class": 11,
        "f:clf_cats_score": 0.9, "f:clf_snnSnVsOthers_score": 0.8,
        "f:fink_science_version": "9.5.0", "f:xm_tns_fullname": "nan",
    }
    row.update(changes)
    return row


@pytest.mark.parametrize("row, expected", [
    ({"f:xm_tns_type": "SN Ia"}, "supernova"),
    ({"f:xm_tns_type": "SLSN-I"}, "supernova"),
    ({"f:xm_tns_type": "CV", "f:xm_milliquas_type": "Q"}, None),
    ({"f:xm_tns_type": "nan", "f:xm_milliquas_type": "QX"}, "quasar"),
    ({"f:xm_milliquas_type": "X"}, None),
    ({"f:xm_milliquas_type": "nan"}, None),
    ({"f:xm_milliquas_type": "None"}, None),
    ({"f:xm_gaiadr3_Plx": 6.0, "f:xm_gaiadr3_e_Plx": 1.0}, "star"),
    ({"f:xm_gaiadr3_Plx": 5.0, "f:xm_gaiadr3_e_Plx": 1.0}, None),
    ({"f:xm_gaiadr3_Plx": "nan", "f:xm_gaiadr3_e_Plx": "nan"}, None),
    ({}, None),
])
def test_truth_kind(row, expected):
    assert truth_kind(row) == expected


def test_ab_mag():
    assert ab_mag(1000.0) == pytest.approx(23.9)


def test_long_ids_stay_exact():
    table = first_labelled([alert(), alert(oid=170028510695916336)])
    assert set(table["object_id"]) == {"170028510695916335", "170028510695916336"}


def test_uses_earliest_alert_that_has_a_label():
    table = first_labelled([
        alert(mjd=3.0, **{"f:clf_cats_class": 21}),
        alert(mjd=1.0, **{"f:clf_cats_class": -1}),
        alert(mjd=2.0),
    ])
    assert table["mjd"].tolist() == [2.0]
    assert table["cats_class"].tolist() == [11]


@pytest.mark.parametrize("first", [
    {"f:fink_science_version": "8.39.0"}, {"r:psfFlux": -50.0}, {"r:psfFlux": 0.0},
])
def test_bad_first_label_drops_the_object(first):
    assert first_labelled([alert(mjd=1.0, **first), alert(mjd=2.0)]).empty


def test_same_supernova_counts_once():
    name = {"f:xm_tns_fullname": "SN 2026abc"}
    table = first_labelled([alert(oid=1, mjd=5.0, **name), alert(oid=2, mjd=4.0, **name)])
    assert table["object_id"].tolist() == ["2"]


def test_name_changes_do_not_hide_a_duplicate():
    table = first_labelled([
        alert(oid=1, mjd=1.0),
        alert(oid=2, mjd=2.0, **{"f:xm_tns_fullname": "AT 2026abc"}),
        alert(oid=1, mjd=3.0, **{"f:xm_tns_fullname": "SN 2026abc"}),
    ])
    assert table["object_id"].tolist() == ["1"]
    assert table["tns_name"].tolist() == ["2026abc"]


def test_second_id_does_not_rescue_a_bad_first_label():
    name = {"f:xm_tns_fullname": "SN 2026abc"}
    old = alert(oid=1, mjd=4.0, **name, **{"f:fink_science_version": "8.39.0"})
    assert first_labelled([old, alert(oid=2, mjd=5.0, **name)]).empty


def test_unnamed_objects_are_not_merged():
    assert len(first_labelled([alert(oid=1), alert(oid=2)])) == 2


def test_empty_input_keeps_columns():
    assert "object_id" in first_labelled([]).columns
