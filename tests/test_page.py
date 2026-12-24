import re
from functools import cache

import pytest
from label_trust.page import _ordinal, render
from label_trust.report import results
from test_report import made_up

RUNS = [{"day": "2026-12-24", "supernovae": 40, "neighbours": 200, "objects_updated": 240,
         "alerts_received": 900, "requests": 12, "failed_requests": 0}]


@cache
def page(**changes):
    history, nights = made_up(**changes)
    return render(results(history, nights, RUNS))


def test_every_slot_is_filled():
    html = page()
    assert "{{" not in html
    assert not re.search(r"\bNone\b|\bNaN\b|\bnan\b", html.split('<script id="data"')[0])
    assert "24 December 2026" in html


def test_verdict_follows_the_numbers():
    # Every quasar and every supernova starts with the label, so it is worth nothing.
    assert "tells you almost nothing" in page()
    history, nights = made_up()
    # Now half of the quasars do not get it.
    spared = set(history.loc[history["kind"] == "quasar", "object_id"].iloc[::2])
    nights.loc[nights["object_id"].isin(spared) & (nights["night_number"] == 1), "is_sn_like"] = False
    history.loc[history["object_id"].isin(spared), "first_is_sn_like"] = False
    assert "tells you almost nothing" not in render(results(history, nights, RUNS))


def test_prediction_text_matches_its_state():
    assert "Not enough data yet" in page(objects=75)
    assert "Not enough data yet" not in page()


@pytest.mark.parametrize("n, text", [(1, "1st"), (2, "2nd"), (3, "3rd"), (10, "10th"), (12, "12th"), (21, "21st")])
def test_ordinals(n, text):
    assert _ordinal(n) == text


def test_page_says_how_many_objects_are_really_used():
    assert "240 caught while new" in page()


def test_data_cannot_break_out_of_its_script_tag():
    history, nights = made_up()
    history.loc[0, "first_version"] = "</script><b>"
    assert "</script><b>" not in render(results(history, nights, RUNS))
