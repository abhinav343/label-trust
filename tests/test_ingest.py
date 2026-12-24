from datetime import date

import pandas as pd
import pytest
from label_trust import ingest
from label_trust.fink import FinkError
from test_objects import alert

SN = {"f:xm_tns_type": "SN Ia", "f:xm_tns_fullname": "SN 2026abc"}


def fake_fink(alerts, broken=()):
    calls = []

    def post(endpoint, payload):
        calls.append((endpoint, payload))
        if endpoint in broken:
            raise FinkError("down")
        if endpoint == "tags":
            return [{"r:diaObjectId": 1, "f:xm_tns_type": "SN Ia"}]
        if endpoint == "conesearch":
            return [{"r:diaObjectId": 2, "r:nDiaSources": 3, "f:xm_milliquas_type": "Q"}]
        wanted = payload["diaObjectId"].split(",")
        return [a for a in alerts if str(a["r:diaObjectId"]) in wanted]

    post.calls = calls
    return post


ALERTS = [alert(oid=1, **SN), alert(oid=2, **{"f:xm_milliquas_type": "Q"})]


def test_first_run_stores_supernovae_and_neighbours(tmp_path):
    report = ingest.refresh(fake_fink(ALERTS), tmp_path, date(2026, 1, 5))
    stored = ingest.read_alerts(tmp_path)
    assert set(stored["object_id"]) == {"1", "2"}
    assert report["failed_requests"] == 0


def test_running_twice_changes_nothing(tmp_path):
    ingest.refresh(fake_fink(ALERTS), tmp_path, date(2026, 1, 5))
    before = ingest.read_alerts(tmp_path)
    ingest.refresh(fake_fink(ALERTS), tmp_path, date(2026, 1, 5))
    pd.testing.assert_frame_equal(before, ingest.read_alerts(tmp_path))


def test_repeated_alerts_are_stored_once(tmp_path):
    ingest.refresh(fake_fink(ALERTS + ALERTS), tmp_path, date(2026, 1, 5))
    assert len(ingest.read_alerts(tmp_path)) == 2


def test_failed_download_keeps_what_was_stored(tmp_path):
    ingest.refresh(fake_fink(ALERTS), tmp_path, date(2026, 1, 5))
    before = ingest.read_alerts(tmp_path)
    report = ingest.refresh(
        fake_fink(ALERTS, broken=("sources",)), tmp_path, date(2026, 1, 6), everything=True)
    assert report["failed_requests"] > 0
    pd.testing.assert_frame_equal(before, ingest.read_alerts(tmp_path))


def test_every_object_is_refreshed_once_a_week():
    ids = [str(170028510695916335 + i) for i in range(200)]
    days = [ingest.due(ids, date(2026, 1, d)) for d in range(1, 8)]
    assert sorted(i for day in days for i in day) == sorted(ids)
    assert max(len(day) for day in days) < 60


def test_missing_values_are_stored_as_missing(tmp_path):
    odd = alert(oid=1, **{**SN, "f:xm_milliquas_type": "Fail", "f:clf_cats_class": -1})
    ingest.refresh(fake_fink([odd]), tmp_path, date(2026, 1, 5))
    row = ingest.read_alerts(tmp_path).iloc[0]
    assert pd.isna(row["milliquas_type"])
    assert pd.isna(row["cats_class"])


def test_neighbour_that_failed_is_asked_for_again(tmp_path):
    good = fake_fink(ALERTS)

    def neighbour_down(endpoint, payload):
        if endpoint == "sources" and payload["diaObjectId"] == "2":
            raise FinkError("down")
        return good(endpoint, payload)

    ingest.refresh(neighbour_down, tmp_path, date(2026, 1, 5))
    assert set(ingest.read_alerts(tmp_path)["object_id"]) == {"1"}
    # The next day is not this object's turn, so only the retry can fetch it.
    day = next(date(2026, 1, d) for d in range(6, 13) if not ingest.due(["2"], date(2026, 1, d)))
    ingest.refresh(good, tmp_path, day)
    assert set(ingest.read_alerts(tmp_path)["object_id"]) == {"1", "2"}


def test_run_log_has_one_line_per_day(tmp_path):
    for day in (5, 5, 6):
        ingest.refresh(fake_fink(ALERTS), tmp_path, date(2026, 1, day))
    assert [run["day"] for run in ingest.read_runs(tmp_path)] == ["2026-01-05", "2026-01-06"]


@pytest.mark.parametrize("failed, requests, ok", [(0, 40, True), (2, 40, True), (3, 40, False)])
def test_run_is_healthy_up_to_five_percent_failures(failed, requests, ok):
    assert ingest.healthy({"failed_requests": failed, "requests": requests}) is ok


def test_old_saved_replies_are_cleared(tmp_path):
    for name in ("2026-01-04", "2026-01-05", "tags"):
        (tmp_path / name).mkdir()
    ingest.clear_old_replies(tmp_path, date(2026, 1, 5))
    assert sorted(p.name for p in tmp_path.iterdir()) == ["2026-01-05", "tags"]
