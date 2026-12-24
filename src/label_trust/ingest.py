"""Keep a local store of every alert for the objects being followed.

Fink always returns an object's whole history, so a refresh replaces that object
completely. A missed day therefore repairs itself at the next refresh.
"""

import argparse
import json
import re
import shutil
import sys
import zlib
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from functools import partial
from pathlib import Path

import pandas as pd

from label_trust.collect import BATCH, Post, alerts_for, known_nearby, supernova_ids
from label_trust.fink import FinkError, post
from label_trust.objects import MISSING, first_labelled

START = date(2026, 1, 1)
PARTS = 7
AT_ONCE = 2

TEXT = {
    "r:band": "band", "f:fink_science_version": "science_version",
    "f:xm_tns_fullname": "tns_fullname", "f:xm_tns_type": "tns_type",
    "f:xm_milliquas_type": "milliquas_type",
}
NUMBER = {
    "r:midpointMjdTai": "mjd", "r:ra": "ra", "r:dec": "dec", "r:psfFlux": "flux_njy",
    "r:snr": "snr", "r:reliability": "reliability", "f:clf_cats_class": "cats_class",
    "f:clf_cats_score": "cats_score", "f:clf_snnSnVsOthers_score": "snn_score",
    "f:xm_gaiadr3_Plx": "parallax", "f:xm_gaiadr3_e_Plx": "parallax_error",
}


def _part(object_id: str) -> int:
    return zlib.crc32(object_id.encode()) % PARTS


def due(ids: list[str], day: date) -> list[str]:
    """The seventh of all objects whose turn it is, so each is asked for weekly."""
    return [i for i in ids if _part(i) == day.toordinal() % PARTS]


def _tidy(rows: list[dict]) -> pd.DataFrame:
    raw = pd.DataFrame(rows)
    table = pd.DataFrame({"object_id": raw["r:diaObjectId"].astype(str)})
    for source, target in TEXT.items():
        # Fink leaves out a column when a whole batch has nothing in it.
        text = raw[source].astype(str) if source in raw else pd.Series("nan", raw.index)
        table[target] = text.where(~text.isin(MISSING)).astype("string")
    for source, target in NUMBER.items():
        number = raw[source] if source in raw else pd.Series(float("nan"), raw.index)
        table[target] = pd.to_numeric(number, errors="coerce").astype("float64")
    table["cats_class"] = table["cats_class"].where(table["cats_class"] != -1)
    table = table.drop_duplicates(["object_id", "mjd"], keep="last")
    return table.sort_values(["object_id", "mjd"], ignore_index=True)


def _write(table: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    unfinished = path.with_suffix(".tmp")
    table.to_parquet(unfinished, index=False)
    unfinished.replace(path)


def read_alerts(store: Path) -> pd.DataFrame:
    parts = sorted((Path(store) / "alerts").glob("part-*.parquet"))
    return pd.concat([pd.read_parquet(p) for p in parts], ignore_index=True)


def _save_alerts(rows: list[dict], store: Path) -> None:
    if not rows:
        return
    new = _tidy(rows)
    for number, group in new.groupby(new["object_id"].map(_part)):
        path = store / "alerts" / f"part-{number}.parquet"
        if path.exists():
            old = pd.read_parquet(path)
            group = pd.concat([old[~old["object_id"].isin(group["object_id"])], group])
        _write(group.sort_values(["object_id", "mjd"], ignore_index=True), path)


def _read_state(store: Path) -> dict:
    path = store / "state.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"supernovae": [], "neighbours": {}, "searched": [], "waiting": []}


def _each(work, items):
    def attempt(item):
        try:
            return work(item)
        except FinkError:
            return None

    with ThreadPoolExecutor(AT_ONCE) as pool:
        return list(pool.map(attempt, items))


def _download(ask: Post, ids: list[str]) -> tuple[list[dict], int, int]:
    """The alerts, how many requests failed, and how many were made."""
    batches = [ids[i:i + BATCH] for i in range(0, len(ids), BATCH)]
    results = _each(lambda batch: alerts_for(ask, batch), batches)
    return [row for r in results if r for row in r], sum(r is None for r in results), len(results)


def read_runs(store: Path) -> list[dict]:
    path = Path(store) / "runs.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def _log_run(store: Path, report: dict) -> None:
    runs = [run for run in read_runs(store) if run["day"] != report["day"]] + [report]
    lines = [json.dumps(run) for run in sorted(runs, key=lambda run: run["day"])]
    (store / "runs.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


def healthy(report: dict) -> bool:
    """Up to 5% of requests may fail, because the next run asks for them again."""
    return report["failed_requests"] <= 0.05 * report["requests"]


def clear_old_replies(folder: Path, day: date) -> None:
    """Drop saved replies from earlier days. Their content is already in the store."""
    for path in Path(folder).glob("*"):
        if re.fullmatch(r"\d{4}-\d\d-\d\d", path.name) and path.name < day.isoformat():
            shutil.rmtree(path)


def refresh(ask: Post, store: Path, day: date, everything: bool = False) -> dict:
    """Find new objects, then update them and today's share of the known ones."""
    store = Path(store)
    state = _read_state(store)
    failed = 0

    supernovae = sorted(set(state["supernovae"]) | set(supernova_ids(ask, START, day)))
    known = set(state["supernovae"])
    todo = supernovae if everything else sorted(
        (set(supernovae) - known) | set(due(supernovae, day)))
    rows, bad, requests = _download(ask, todo)
    failed += bad

    # Look for known stars and quasars around each supernova, once.
    fresh = first_labelled(rows) if rows else pd.DataFrame(columns=["object_id"])
    fresh = fresh[~fresh["object_id"].isin(state["searched"])]
    places = list(fresh[["object_id", "ra", "dec"]].itertuples(index=False)) if len(fresh) else []
    found = _each(lambda p: known_nearby(ask, p.ra, p.dec), places)
    failed += sum(f is None for f in found)
    requests += len(found)
    before = set(state["neighbours"]) - set(state["waiting"])
    for place, kinds in zip(places, found):
        if kinds is not None:
            state["searched"].append(place.object_id)
            state["neighbours"].update(kinds)

    near = sorted(set(state["neighbours"]) - set(supernovae))
    todo = near if everything else sorted((set(near) - before) | set(due(near, day)))
    more, bad, made = _download(ask, todo)
    failed += bad
    requests += made

    _save_alerts(rows + more, store)
    # Anything asked for but not received waits here, and the next run retries it.
    received = {str(r["r:diaObjectId"]) for r in rows + more}
    stored = received | known | before
    state["supernovae"] = [i for i in supernovae if i in stored]
    state["neighbours"] = dict(sorted(state["neighbours"].items()))
    state["waiting"] = sorted(set(near) - stored)
    state["searched"] = sorted(state["searched"])
    store.mkdir(parents=True, exist_ok=True)
    (store / "state.json").write_text(json.dumps(state, indent=0), encoding="utf-8")
    report = {
        "day": day.isoformat(), "supernovae": len(state["supernovae"]),
        "neighbours": len(state["neighbours"]), "objects_updated": len(received),
        "alerts_received": len(rows) + len(more), "waiting": len(state["waiting"]),
        "requests": requests, "failed_requests": failed,
    }
    _log_run(store, report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--day", type=date.fromisoformat, default=date.today())
    parser.add_argument("--store", type=Path, default=Path("data/store"))
    parser.add_argument("--everything", action="store_true")
    options = parser.parse_args()
    # Saved replies are kept per day: an interrupted run picks up where it
    # stopped, and tomorrow's run asks again.
    ask = partial(post, cache_dir=Path("data/raw") / options.day.isoformat())
    report = refresh(ask, options.store, options.day, options.everything)
    clear_old_replies(Path("data/raw"), options.day)
    print(json.dumps(report))
    if not healthy(report):
        sys.exit("Too many requests failed. What arrived is stored, the rest is retried next run.")


if __name__ == "__main__":
    main()
