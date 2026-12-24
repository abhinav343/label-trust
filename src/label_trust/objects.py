"""Decide what each object really is, and find its first label."""

import math

import pandas as pd

MISSING = {"nan", "None", "Fail", ""}
NO_CLASS = -1
SKIP_VERSION = "8.39.0"
MIN_PARALLAX_SIGMA = 5
# First letter of a Milliquas type that means "classified as an active galaxy".
MILLIQUAS_CLASSIFIED = "QABKN"

COLUMNS = [
    "object_id", "tns_name", "mjd", "ra", "dec", "band", "mag",
    "version", "cats_class", "cats_score", "snn_score",
]


def _text(value) -> str | None:
    text = str(value)
    return None if text in MISSING else text


def _number(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(number) else number


def truth_kind(row: dict) -> str | None:
    """"supernova", "quasar", "star", or None when the object is not known."""
    confirmed = _text(row.get("f:xm_tns_type"))
    if confirmed:
        return "supernova" if confirmed.startswith(("SN", "SLSN")) else None
    milliquas = _text(row.get("f:xm_milliquas_type"))
    if milliquas and milliquas[0] in MILLIQUAS_CLASSIFIED:
        return "quasar"
    parallax = _number(row.get("f:xm_gaiadr3_Plx"))
    error = _number(row.get("f:xm_gaiadr3_e_Plx"))
    if parallax and error and parallax / error > MIN_PARALLAX_SIGMA:
        return "star"
    return None


def ab_mag(flux_njy: float) -> float:
    return 31.4 - 2.5 * math.log10(flux_njy)


def first_labelled(rows: list[dict]) -> pd.DataFrame:
    """One row per object, taken from the first alert that carries a label.

    An object is dropped if that first label is unusable. Falling back to a
    later alert would pass off an old object as a new one.
    """
    first: dict[str, dict] = {}
    name: dict[str, str] = {}
    for row in sorted(rows, key=lambda r: r["r:midpointMjdTai"]):
        object_id = str(row["r:diaObjectId"])
        full_name = _text(row.get("f:xm_tns_fullname"))
        if full_name:
            name[object_id] = full_name.split()[-1]
        if row["f:clf_cats_class"] != NO_CLASS:
            first.setdefault(object_id, row)

    seen: set[str] = set()
    table = []
    for object_id, row in first.items():
        tns_name = name.get(object_id)
        if tns_name in seen:
            continue
        if tns_name:
            seen.add(tns_name)
        if row["f:fink_science_version"] == SKIP_VERSION or row["r:psfFlux"] <= 0:
            continue
        table.append([
            object_id, tns_name, row["r:midpointMjdTai"], row["r:ra"], row["r:dec"],
            row["r:band"], ab_mag(row["r:psfFlux"]), row["f:fink_science_version"],
            row["f:clf_cats_class"], row["f:clf_cats_score"],
            row["f:clf_snnSnVsOthers_score"],
        ])
    return pd.DataFrame(table, columns=COLUMNS)
