import pytest
from label_trust import ingest, warehouse
from label_trust.objects import first_labelled
from test_objects import alert

Q = {"f:xm_milliquas_type": "Q"}


def history(oid, labels, versions=None, start=61350.6, **changes):
    """One alert a night; None means the classifier gave no label."""
    versions = versions or ["9.5.0"] * len(labels)
    return [
        alert(oid=oid, mjd=start + i, **{
            "f:clf_cats_class": -1 if label is None else label,
            "f:fink_science_version": version, **changes})
        for i, (label, version) in enumerate(zip(labels, versions))
    ]


ROWS = [
    *history(1, [11, 11, 22, 11], **Q),
    *history(2, [11, 11, 22], ["9.5.0", "9.5.0", "9.7.0"], **Q),
    *history(3, [None, 11, 11], **Q),
    *history(4, [22, 11], **Q),
    *history(5, [11, 11], ["8.39.0", "9.5.0"], **Q),
    *history(6, [11], **Q, **{"r:psfFlux": -5.0}),
    *history(7, [11, 11], **{"f:xm_tns_type": "SN Ia", "f:xm_tns_fullname": "SN 2026abc"}),
    *history(8, [11], start=61352.6, **{"f:xm_tns_type": "SN Ia", "f:xm_tns_fullname": "AT 2026abc"}),
    *history(9, [11], **{"f:xm_tns_type": "CV", **Q}),
    *history(10, [11]),
    # Two alerts in one night: the later one counts.
    alert(oid=11, mjd=61350.6, **Q),
    alert(oid=11, mjd=61350.9, **{**Q, "f:clf_cats_class": 21}),
    # The same observing night on either side of midnight UTC.
    alert(oid=12, mjd=61350.95, **Q),
    alert(oid=12, mjd=61351.05, **Q),
]


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    path = tmp_path_factory.mktemp("store")
    ingest._save_alerts(ROWS, path)
    assert warehouse.build(path) == []
    return path


def test_what_became_of_each_first_label(store):
    table = warehouse.read(store, "select * from mart_object_history").set_index("object_id")
    outcomes = table["outcome"].to_dict()
    assert outcomes == {
        "1": "changed its mind", "2": "software update", "3": "still sn-like",
        "4": "never sn-like", "7": "still sn-like", "11": "never sn-like",
        "12": "still sn-like",
    }
    assert table.loc["1", "end_night_number"] == 3
    assert table.loc["1", "end_days"] == 2
    assert table.loc["3", "nights"] == 2
    assert table.loc["12", "nights"] == 1


def test_same_objects_as_the_step_1_code(store):
    known = "('supernova', 'quasar', 'star')"
    kinds = warehouse.read(store, f"select object_id from dim_object where kind in {known}")
    expected = set(first_labelled(ROWS)["object_id"]) & set(kinds["object_id"])
    actual = warehouse.read(store, "select object_id from mart_object_history")
    assert set(actual["object_id"]) == expected


def test_label_changes_are_listed(store):
    changes = warehouse.read(store, """
        select old_class, new_class from fct_label_change
        where object_id = '1' order by night""")
    assert changes.values.tolist() == [[11, 22], [22, 11]]


def test_building_again_keeps_one_history_row_and_announces_new_software(store):
    rows = history(1, [11, 11, 22, 11], ["9.5.0"] * 3 + ["99.0.0"], **Q)
    ingest._save_alerts(rows, store)
    assert any("known_versions" in test for test in warehouse.build(store))
    rows = warehouse.read(store, "select count(*) as n from snap_object_kind where object_id = '1'")
    assert rows["n"].item() == 1
