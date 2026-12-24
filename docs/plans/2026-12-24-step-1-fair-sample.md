# Step 1: Fair-sample check

**Goal:** Count how many confirmed supernovae can be paired with a known star or quasar that is nearby in the sky and has the same software version, filter band and brightness.

**How:** A small Python package downloads from Fink and saves every reply. Plain functions sort objects into types, find each one's first label, and pair them up. One script prints the count and the decision.

**Tools:** Python 3.12, requests, pandas, scipy, pytest, managed with uv.

**Design:** [../design.md](../design.md)

## Rules for every task

- Source: `https://api.lsst.fink-portal.org/api/v1/`, POST with JSON. No key.
- At most 2 requests at a time, 60 second timeout, 3 tries. Never download the same thing twice.
- Object IDs are **text** from the moment they arrive.
- `"nan"`, `"None"`, `"Fail"`, `""` and a CATS class of `-1` all mean missing.
- Leave out software version `8.39.0`.
- Downloads go in `data/`, which git ignores. Nothing is published in this step.
- Use nothing from rubin-alert-monitor.

## What is most likely to go wrong

| Problem | What should happen | Test in |
|---|---|---|
| IDs have 18 digits and pandas turns them into rounded decimals | IDs stay exact | Task 2 |
| Fink answers with an error message instead of data | Stop with a clear error, save nothing | Task 1 |
| One supernova has two Rubin IDs, or its name changes when confirmed | It counts once | Task 2 |
| Pairing first-come-first-served misses possible pairs | The largest possible number of pairs is found | Task 3 |
| A search hits its row limit and is silently cut short | Stop with a clear error | Task 4 |

## Files

| File | Job |
|---|---|
| `src/label_trust/fink.py` | Talk to Fink, save replies |
| `src/label_trust/objects.py` | Decide what each object is, find its first label |
| `src/label_trust/match.py` | Pair supernovae with controls, make the decision |
| `src/label_trust/collect.py` | Choose what to download |
| `scripts/fair_sample.py` | Run it all and print the result |

---

## Task 1: Download safely

**You produce:** `class FinkError(Exception)` and `post(endpoint: str, payload: dict, cache_dir: Path) -> list[dict]`

- [x] **Set up.** In `D:\github-projects\label-trust`: `git init`, then `uv init --package --python 3.12 --name label-trust`, `uv add requests pandas scipy`, `uv add --dev pytest`. Put `data/` and `.venv/` in `.gitignore`.
- [x] **Add the test** as `tests/test_fink.py`:

```python
import pytest
import requests
from label_trust import fink


class Reply:
    def __init__(self, body, status=200):
        self.body, self.status_code = body, status

    def json(self):
        return self.body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))


def fake(monkeypatch, replies):
    calls = []

    def _post(url, json=None, timeout=None):
        calls.append((url, json, timeout))
        reply = replies[min(len(calls), len(replies)) - 1]
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(fink.requests, "post", _post)
    monkeypatch.setattr(fink.time, "sleep", lambda s: None)
    return calls


def test_second_call_uses_saved_copy(monkeypatch, tmp_path):
    calls = fake(monkeypatch, [Reply([{"a": 1}])])
    assert fink.post("tags", {"tag": "in_tns"}, tmp_path) == [{"a": 1}]
    assert fink.post("tags", {"tag": "in_tns"}, tmp_path) == [{"a": 1}]
    assert len(calls) == 1
    assert calls[0][0] == "https://api.lsst.fink-portal.org/api/v1/tags"
    assert calls[0][2] == 60


def test_different_requests_are_saved_separately(monkeypatch, tmp_path):
    fake(monkeypatch, [Reply([1]), Reply([2])])
    assert fink.post("tags", {"n": 1}, tmp_path) == [1]
    assert fink.post("tags", {"n": 2}, tmp_path) == [2]


def test_timeout_is_retried(monkeypatch, tmp_path):
    calls = fake(monkeypatch, [requests.Timeout(), requests.Timeout(), Reply([])])
    assert fink.post("tags", {}, tmp_path) == []
    assert len(calls) == 3


def test_error_message_stops_and_saves_nothing(monkeypatch, tmp_path):
    fake(monkeypatch, [Reply({"status": "error", "text": "too many"})])
    with pytest.raises(fink.FinkError, match="too many"):
        fink.post("tags", {}, tmp_path)
    assert list(tmp_path.rglob("*.json")) == []


def test_gives_up_after_three_tries(monkeypatch, tmp_path):
    calls = fake(monkeypatch, [requests.Timeout()])
    with pytest.raises(fink.FinkError):
        fink.post("tags", {}, tmp_path)
    assert len(calls) == 3
```

- [x] **See it fail:** `uv run pytest tests/test_fink.py`. Expect an import error.
- [x] **Write `post`.** Name each saved file with a hash of the endpoint and the payload (keys sorted). Write to a temporary name and rename it, so a crash never leaves half a file. Any reply that is not a list is an error.
- [x] **See it pass:** the same command, 5 passed.
- [x] **Commit:** `add Fink client with saved replies`

**Be ready to explain:** why save raw replies before cleaning them?

---

## Task 2: Decide what each object is

**You produce, in `objects.py`:**
- `truth_kind(row: dict) -> str | None` gives `"supernova"`, `"quasar"`, `"star"` or `None`
- `ab_mag(flux_njy: float) -> float`, which is `31.4 - 2.5 * log10(flux)`
- `first_labelled(rows: list[dict]) -> pd.DataFrame`, one row per object, columns `object_id, tns_name, mjd, ra, dec, band, mag, version, cats_class, cats_score, snn_score`

**Rules**
- Supernova: `f:xm_tns_type` starts with `SN` or `SLSN`.
- Quasar: the first letter of `f:xm_milliquas_type` is Q, A, B, K or N. Look these up in the Milliquas catalogue notes. A lone `X` or `R` only means an X-ray or radio match, so it does not count.
- Star: `f:xm_gaiadr3_Plx / f:xm_gaiadr3_e_Plx` is above 5.
- A missing column means the same as a missing value: Fink leaves a column out when a whole batch has nothing in it.
- Check in that order. A confirmed type that is not a supernova gives `None`.
- First label: the earliest alert whose `f:clf_cats_class` is not missing.
- `tns_name` is the newest name found on **any** of the object's alerts, without its `AT ` or `SN ` prefix. New objects start with no name, get an `AT` name, and switch to `SN` once confirmed.
- If two IDs share a `tns_name`, keep only the one labelled first.
- **After that**, drop the object if that alert is version `8.39.0` or has `r:psfFlux` of zero or less. Do not move on to a later alert, or to the supernova's other ID, because that would no longer be the first label.

- [x] **Add the test** as `tests/test_objects.py`:

```python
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
```

- [x] **See it fail**, write the three functions, **see it pass:** `uv run pytest tests/test_objects.py`, 22 passed.
- [x] **Commit:** `add object types and first labels`

**Be ready to explain:** why drop an object with a bad first label instead of using its second?

---

## Task 3: Pair them fairly

**You produce, in `match.py`:**
- `match_pairs(sn: pd.DataFrame, controls: pd.DataFrame, max_mag: float, max_deg: float = 0.5) -> pd.DataFrame` with columns `sn_id, control_id`. Both inputs are tables from `first_labelled`.
- `decide(pairs: int) -> str` gives `"full"` at 40 or more, `"no-model"` at 20 to 39, `"rethink"` below 20

A pair is allowed when `version` and `band` are equal, the brightness gap is at most `max_mag`, and the distance on the sky is at most `max_deg`. Each object is used once.

- [x] **Add the test** as `tests/test_match.py`:

```python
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
```

- [x] **See it fail**, write both functions, **see it pass:** `uv run pytest tests/test_match.py`, 16 passed. Use `scipy.sparse.csgraph.maximum_bipartite_matching` for the pairing. It returns -1 where there is no partner.
- [x] **Commit:** `add fair matching`

**Be ready to explain:** in `test_finds_the_most_pairs`, what goes wrong if `s1` simply takes its closest control?

---

## Task 4: Choose what to download

**You produce, in `collect.py`** (each takes `post`, a function `(endpoint, payload) -> list[dict]`, so tests need no internet):
- `supernova_ids(post, start: date, end: date) -> list[str]`
- `alerts_for(post, ids: list[str]) -> list[dict]`
- `control_ids(post, ra: float, dec: float, limit: int = 60, seed: int = 0) -> list[str]`

**Requests**

| Function | Endpoint | Payload |
|---|---|---|
| `supernova_ids` | `tags`, one request per 7 days | `tag` `in_tns`, `n` 50000, `startdate`, `stopdate`, `columns` `r:diaObjectId,f:xm_tns_type` |
| `alerts_for` | `sources`, 20 IDs per request | `diaObjectId` joined by commas, `columns` with every `r:` and `f:` name in the Task 2 test's `alert`, plus `f:xm_tns_type`, `f:xm_milliquas_type`, `f:xm_gaiadr3_Plx`, `f:xm_gaiadr3_e_Plx` |
| `control_ids` | `conesearch` | `ra`, `dec`, `radius` 1800, `n` 100, `startdate` `2026-01-01`, `kind` `across` |

`control_ids` keeps quasars and stars with `r:nDiaSources` of 2 or more. If there are more than `limit`, it takes a random sample using `seed`, never the first ones, because their order may not be random. (`n` 100 is the largest value Fink accepts. It still returned thousands of objects in testing.)

- [x] **Add the test** as `tests/test_collect.py`:

```python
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
```

- [x] **See it fail**, write the functions, **see it pass:** `uv run pytest`, 47 passed in total.
- [x] **Commit:** `add supernova and control search`

---

## Task 5: Run it and decide

**You produce:** `scripts/fair_sample.py` and `docs/step-1-result.md`

- [x] **Write the script.** Supernova IDs from 1 January 2026 to today, their alerts, their first labels. Then controls around each supernova, two searches at a time, and their first labels. Work out each control's type again from its alerts with `truth_kind`, and keep only quasars and stars. If any alert says supernova, it is not a control. If one search fails after its retries, record it and carry on.
- [x] **Print:** supernovae found and usable; usable supernovae by discovery year (the year in the name, since an older one is not a new object); searches that failed; controls by type; pairs at 0.5 mag and at 1.0 mag; pairs by control type and by version; the decision.
- [x] **Run it:** `uv run python scripts/fair_sample.py`. The searches took from 3 to 40 seconds each in testing, so allow several minutes. Because replies are saved, a second run only repeats failed searches. Run again until at most 5% have failed.
- [x] **Check three pairs by hand** on the Fink website: is the supernova really confirmed, and is the control really a star or quasar?
- [x] **Write the result:** the counts, the date, the decision, and anything odd.
- [x] **Commit:** `record step 1 result`

**The rule, fixed before seeing the answer:** the decision uses pairs within **0.5 mag**. The 1.0 mag count is only for information. If 0.5 gives 35 pairs and 1.0 gives 60, the answer is still "no-model".

**What to expect:** a trial of these rules on 24 December found 122 usable supernovae, with duplicates removed. If you get fewer than 80 or more than 200, look for a mistake before trusting the count. How many can be paired is not known yet.

**A warning sign:** if nearly all controls are stars or nearly all are quasars, say so in the result. The later findings would then apply only to that type.
