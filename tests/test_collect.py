from datetime import date

import pytest
from label_trust.collect import alerts_for, control_ids, supernova_ids


def test_supernova_ids_by_week():
    asked = []

    def post(endpoint, payload):
        asked.append((endpoint, payload["startdate"], payload["stopdate"]))
        return [{"r:diaObjectId": 2, "f:xm_tns_type": "SN Ia"},
                {"r:diaObjectId": 1, "f:xm_tns_type": "nan"},
                {"r:diaObjectId": 2, "f:xm_tns_type": "SN Ia"}]

    assert supernova_ids(post, date(2026, 1, 1), date(2026, 1, 10)) == ["2"]
    assert asked == [("tags", "2026-01-01", "2026-01-08"), ("tags", "2026-01-08", "2026-01-10")]


def test_cut_short_search_is_an_error():
    row = {"r:diaObjectId": 1, "f:xm_tns_type": "nan"}
    with pytest.raises(RuntimeError, match="50000"):
        supernova_ids(lambda e, p: [row] * 50000, date(2026, 1, 1), date(2026, 1, 2))


def test_alerts_in_batches_of_20():
    sizes = []

    def post(endpoint, payload):
        sizes.append(len(payload["diaObjectId"].split(",")))
        return [{"x": 1}]

    assert len(alerts_for(post, [str(i) for i in range(45)])) == 3
    assert sizes == [20, 20, 5]


def test_control_sample_is_repeatable():
    rows = [{"r:diaObjectId": i, "r:nDiaSources": 2, "f:xm_milliquas_type": "Q"} for i in range(100)]
    rows.append({"r:diaObjectId": 500, "r:nDiaSources": 1, "f:xm_milliquas_type": "Q"})
    rows.append({"r:diaObjectId": 501, "r:nDiaSources": 9, "f:xm_tns_type": "SN Ia"})
    first = control_ids(lambda e, p: rows, 35.0, -5.0)
    assert len(first) == 60
    assert first == control_ids(lambda e, p: rows[::-1], 35.0, -5.0)
    assert not {"500", "501"} & set(first)
    assert set(first) != {str(i) for i in range(60)}


def test_control_search_asks_only_for_what_it_needs():
    asked = {}
    control_ids(lambda e, p: asked.update(p) or [], 35.0, -5.0)
    columns = asked["columns"].split(",")
    # Fink refuses to filter on dates unless this column is requested.
    assert "f:firstDiaSourceMjdTaiFink" in columns
    assert {"r:diaObjectId", "r:nDiaSources", "f:xm_tns_type"} <= set(columns)
