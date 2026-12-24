# Step 1 result: fair-sample check

Run on 24 December 2026 with `scripts/fair_sample.py --end 2026-12-24`. No request failed.

## Decision

**19 pairs within 0.5 magnitudes, so "rethink".** The cut-off, set before the run, was 20 for a reduced project and 40 for the full one.

| | Count |
|---|---|
| Usable supernovae | 97 (93 discovered in 2026) |
| Usable controls | 496 (393 quasars, 103 stars) |
| Pairs within 0.5 mag | 19 (17 quasars, 2 stars) |
| Pairs within 1.0 mag, for information only | 25 (20 quasars, 5 stars) |

Three pairs, picked at random, were checked against the raw alerts. Types, brightness, band, version and distance were all right.

## Why so few

Supernovae that still have at least one possible partner after each rule:

| Rule added | Supernovae left |
|---|---|
| Within 0.5 degrees | 72 of 97 |
| Same software version | 52 |
| Same band | 46 |
| Within 0.5 magnitudes | 19 |

Brightness is the main obstacle. The typical supernova is magnitude 20.3, and the typical quasar 22.7 and star 22.8. Confirmed supernovae are bright because bright ones are easier to confirm.

**A limit in the method:** the plan sampled at most 60 controls around each supernova, to keep downloads small. The searches saw 8,855 known quasars and stars, and 3,153 were downloaded. Downloading the rest would probably add pairs. That was not done after seeing the result, because it would mean changing the test until it passed. Even a few more pairs would leave a small sample.

## What the data can support instead

These numbers were looked at after the decision, so they are leads and not findings.

| First label is "supernova-like" | Count |
|---|---|
| Supernovae | 95 of 97 |
| Known quasars | 357 of 393 |
| Known stars | 98 of 103 |

- For 91 of those 357 quasars the label later changed. For the other 266 it had not changed yet.
- 275 of the 393 quasars have labels on three or more nights. Only 15 of the 103 stars do.

So the data is rich in false alarms and poor in fairly matched supernovae.
