"""Turn the tables into the one results file the public page reads."""

import argparse
import json
import math
from pathlib import Path

import pandas as pd

from label_trust.analysis import evidence_table, incidence_with_range, label_endings
from label_trust.ingest import read_runs
from label_trust.page import render
from label_trust.predict import evaluate, night_rows, split_by_date
from label_trust.warehouse import read

SMALLEST_GROUP = 20
SMALLEST_TEST = 20

HISTORY = "select * from mart_object_history order by object_id"
NIGHTS = """
    select n.*, h.kind, h.first_mag, h.ra, h.dec
    from int_label_night as n
    inner join mart_object_history as h using (object_id)
    order by n.object_id, n.night"""


def _clean(value):
    """JSON has no NaN, so missing numbers become null."""
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    if hasattr(value, "item"):
        value = value.item()
    if value is None or value is pd.NA or (isinstance(value, float) and not math.isfinite(value)):
        return None
    return round(value, 5) if isinstance(value, float) else value


def _duration(history: pd.DataFrame) -> dict:
    result = {}
    endings = label_endings(history)
    for kind, group in endings.groupby("kind"):
        if len(group) < SMALLEST_GROUP:
            continue
        # Stop where too few objects are left to say anything.
        enough = [n for n in range(1, int(group["last_night"].max()) + 1)
                  if (group["last_night"] >= n).sum() >= SMALLEST_GROUP]
        curve = incidence_with_range(group, enough[-1])
        result[kind] = {
            "objects": len(group),
            "outcomes": group["outcome"].value_counts().to_dict(),
            "median_nights_seen": group["nights"].median(),
            "median_days_to_change": group.loc[group["reason"] == "mind", "end_days"].median(),
            "curve": curve.reset_index(names="night").to_dict("records"),
        }
    return result


def _prediction(history: pd.DataFrame, nights: pd.DataFrame) -> dict:
    wrong = history[history["first_is_sn_like"] & history["kind"].isin(["quasar", "star"])]
    rows = night_rows(nights[nights["object_id"].isin(wrong["object_id"])])
    train, test = split_by_date(rows) if len(rows) else (rows, rows)
    changes = {"changes_in_training": int(train["ends_next"].sum()),
               "changes_in_test": int(test["ends_next"].sum()), "changes_needed": SMALLEST_TEST}
    if min(changes["changes_in_training"], changes["changes_in_test"]) < SMALLEST_TEST:
        return {"ready": False, **changes}
    return {"ready": True, **changes, **evaluate(rows)}


def _example(history: pd.DataFrame, nights: pd.DataFrame) -> dict | None:
    """The quasar first called a supernova that has been labelled on most nights."""
    wrong = history[history["first_is_sn_like"] & (history["kind"] == "quasar")]
    if wrong.empty:
        return None
    pick = wrong.sort_values(["nights", "object_id"], ascending=[False, True]).iloc[0]
    story = nights[nights["object_id"] == pick["object_id"]].sort_values("night")
    return {"object_id": pick["object_id"], "outcome": pick["outcome"],
            "nights": story[["night_number", "days_since_first", "is_sn_like"]].to_dict("records")}


def results(history: pd.DataFrame, nights: pd.DataFrame, runs: list[dict]) -> dict:
    counts = {
        kind: {"objects": len(group), "first_sn_like": int(group["first_is_sn_like"].sum()),
               "median_first_mag": group["first_mag"].median()}
        for kind, group in history.groupby("kind")}
    return _clean({
        "runs": runs[-30:],
        "counts": counts,
        "labelled_nights": len(nights),
        "versions": history["first_version"].value_counts().to_dict(),
        "evidence": evidence_table(nights).to_dict("records"),
        "duration": _duration(history),
        "prediction": _prediction(history, nights),
        "example": _example(history, nights),
    })


def once(store: Path, out: dict, day: str) -> dict:
    """Score the prediction the first day there is enough data, then keep that answer.

    Scoring again every day would give a weak model many chances to look good.
    """
    path = Path(store) / "prediction.json"
    if path.exists():
        return {**out, "prediction": json.loads(path.read_text(encoding="utf-8"))}
    if not out["prediction"]["ready"]:
        return out
    prediction = {"scored_on": day, **out["prediction"]}
    path.write_text(json.dumps(prediction, indent=1), encoding="utf-8")
    return {**out, "prediction": prediction}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, default=Path("data/store"))
    parser.add_argument("--out", type=Path, default=Path("site/results.json"))
    options = parser.parse_args()
    runs = read_runs(options.store)
    out = results(read(options.store, HISTORY), read(options.store, NIGHTS), runs)
    out = once(options.store, out, runs[-1]["day"])
    options.out.parent.mkdir(parents=True, exist_ok=True)
    options.out.write_text(json.dumps(out, indent=1, allow_nan=False), encoding="utf-8")
    options.out.with_name("index.html").write_text(render(out), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("counts", "labelled_nights", "versions")}))


if __name__ == "__main__":
    main()
