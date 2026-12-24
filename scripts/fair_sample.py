"""Step 1: can confirmed supernovae be paired fairly with known stars and quasars?"""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from functools import partial
from pathlib import Path

import pandas as pd

from label_trust.collect import BATCH, alerts_for, control_ids, supernova_ids
from label_trust.fink import FinkError, post
from label_trust.match import decide, match_pairs
from label_trust.objects import first_labelled, truth_kind

DATA = Path(__file__).resolve().parents[1] / "data"
AT_ONCE = 2


def in_parallel(work, items):
    """Results in order, with None where a request failed, plus the failures."""
    def attempt(item):
        try:
            return work(item), None
        except FinkError as error:
            return None, str(error)

    with ThreadPoolExecutor(AT_ONCE) as pool:
        done = list(pool.map(attempt, items))
    return [result for result, _ in done], [error for _, error in done if error]


def all_alerts(ask, ids):
    batches = [ids[i:i + BATCH] for i in range(0, len(ids), BATCH)]
    results, errors = in_parallel(lambda batch: alerts_for(ask, batch), batches)
    return [row for result in results if result for row in result], len(batches), errors


def control_kinds(rows):
    """Type of each object, or None if any alert calls it a confirmed transient."""
    kinds, confirmed = {}, set()
    for row in rows:
        object_id = str(row["r:diaObjectId"])
        if str(row.get("f:xm_tns_type")) not in ("nan", "None", "Fail", ""):
            confirmed.add(object_id)
        kind = truth_kind(row)
        if kind in ("quasar", "star"):
            kinds.setdefault(object_id, kind)
    return {k: v for k, v in kinds.items() if k not in confirmed}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--end", type=date.fromisoformat, default=date.today())
    end = parser.parse_args().end
    ask = partial(post, cache_dir=DATA / "raw")

    ids = supernova_ids(ask, date(2026, 1, 1), end)
    rows, batches, errors = all_alerts(ask, ids)
    sn = first_labelled(rows)
    print(f"Supernovae: {len(ids)} object ids, {len(sn)} usable", flush=True)
    print(f"  alert batches failed: {len(errors)} of {batches}")
    print(f"  by discovery year: {dict(Counter(str(n)[:4] for n in sn['tns_name']))}")

    places = list(zip(sn["ra"], sn["dec"]))
    found, errors = in_parallel(lambda p: control_ids(ask, *p), places)
    print(f"Sky searches failed: {len(errors)} of {len(places)}", flush=True)
    for error, count in Counter(errors).most_common(3):
        print(f"  {count} x {error[:150]}")

    near = sorted({object_id for result in found if result for object_id in result})
    rows, batches, errors = all_alerts(ask, near)
    kinds = control_kinds(rows)
    controls = first_labelled(rows)
    controls["kind"] = controls["object_id"].map(kinds)
    controls = controls[controls["kind"].notna()].reset_index(drop=True)
    print(f"Controls: {len(near)} object ids, {len(controls)} usable "
          f"{controls['kind'].value_counts().to_dict()}")
    print(f"  alert batches failed: {len(errors)} of {batches}")

    results = DATA / "results"
    results.mkdir(parents=True, exist_ok=True)
    sn.to_csv(results / "supernovae.csv", index=False)
    controls.to_csv(results / "controls.csv", index=False)
    counts = {}
    for max_mag in (0.5, 1.0):
        pairs = match_pairs(sn, controls, max_mag)
        counts[max_mag] = len(pairs)
        detail = pairs.merge(controls, left_on="control_id", right_on="object_id")
        pairs.to_csv(results / f"pairs_{max_mag}.csv", index=False)
        print(f"Pairs within {max_mag} mag: {len(pairs)}  "
              f"{detail['kind'].value_counts().to_dict()}  "
              f"{detail['version'].value_counts().to_dict()}")
    print(f"Decision (0.5 mag): {decide(counts[0.5])}")
    print("Median brightness:", pd.Series({
        "supernovae": sn["mag"].median(), **controls.groupby("kind")["mag"].median(),
    }).round(1).to_dict())


if __name__ == "__main__":
    main()
