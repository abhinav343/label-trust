"""Choose which objects to download."""

import random
from collections.abc import Callable
from datetime import date, timedelta

from label_trust.objects import truth_kind

Post = Callable[[str, dict], list[dict]]

ROW_LIMIT = 50000
BATCH = 20
ALERT_COLUMNS = ",".join([
    "r:diaObjectId", "r:midpointMjdTai", "r:ra", "r:dec", "r:band", "r:psfFlux",
    "r:snr", "r:reliability",
    "f:clf_cats_class", "f:clf_cats_score", "f:clf_snnSnVsOthers_score",
    "f:fink_science_version", "f:xm_tns_fullname", "f:xm_tns_type",
    "f:xm_milliquas_type", "f:xm_gaiadr3_Plx", "f:xm_gaiadr3_e_Plx",
])
# The last column is not used here, but Fink needs it to filter on dates.
CONTROL_COLUMNS = ",".join([
    "r:diaObjectId", "r:nDiaSources", "f:xm_tns_type", "f:xm_milliquas_type",
    "f:xm_gaiadr3_Plx", "f:xm_gaiadr3_e_Plx", "f:firstDiaSourceMjdTaiFink",
])


def supernova_ids(post: Post, start: date, end: date) -> list[str]:
    """Objects whose alerts carry a confirmed supernova type, week by week."""
    found = set()
    while start < end:
        stop = min(start + timedelta(days=7), end)
        rows = post("tags", {
            "tag": "in_tns", "n": ROW_LIMIT,
            "startdate": start.isoformat(), "stopdate": stop.isoformat(),
            "columns": "r:diaObjectId,f:xm_tns_type",
        })
        if len(rows) >= ROW_LIMIT:
            raise RuntimeError(f"{start} to {stop} hit the {ROW_LIMIT} row limit")
        found |= {str(r["r:diaObjectId"]) for r in rows if truth_kind(r) == "supernova"}
        start = stop
    return sorted(found)


def alerts_for(post: Post, ids: list[str]) -> list[dict]:
    rows = []
    for i in range(0, len(ids), BATCH):
        rows += post("sources", {
            "diaObjectId": ",".join(ids[i:i + BATCH]), "columns": ALERT_COLUMNS})
    return rows


def known_nearby(post: Post, ra: float, dec: float) -> dict[str, str]:
    """Type of every known star and quasar within half a degree."""
    rows = post("conesearch", {
        "ra": ra, "dec": dec, "radius": 1800, "n": 100,
        "startdate": "2026-01-01", "kind": "across",
        "columns": CONTROL_COLUMNS,
    })
    kinds = {str(r["r:diaObjectId"]): truth_kind(r) for r in rows
             if (r.get("r:nDiaSources") or 0) >= 2}
    return {i: kind for i, kind in kinds.items() if kind in ("quasar", "star")}


def control_ids(post: Post, ra: float, dec: float, limit: int = 60,
                seed: int = 0) -> list[str]:
    """A random sample of the known stars and quasars nearby."""
    found = sorted(known_nearby(post, ra, dec))
    if len(found) <= limit:
        return found
    return sorted(random.Random(seed).sample(found, limit))
