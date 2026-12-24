# Label Trust: design

Status: approved 24 December 2026. Changed the same day after step 1 found only 19 fairly matched pairs (see [step-1-result.md](step-1-result.md)).

## The two questions

1. **Is a "supernova" label worth believing?** How much more often do real supernovae get it than known quasars and stars?
2. **How long do false alarms last?** When a known quasar or star is called a supernova, how many nights until the label changes, and can that be predicted?

The first question has few supernovae and no fair brightness match, so it is reported as a description with its limits. The second has thousands of known quasars and stars, and gets the full analysis.

**Why it matters.** The Rubin Observatory sends out far more alerts than telescopes can follow up. Acting on a wrong label wastes telescope time. The same problem exists wherever an early automatic flag gets revised later, such as fraud alerts or fault warnings.

**Why this project.** It should show data engineering (a pipeline that runs every day and is tested) and data science (honest inference with small, biased samples) in one piece of work that you can explain in an interview.

## What is already out there

| Work | What it does | How this differs |
|---|---|---|
| metaDEBASS (trivialTZ/rubin_hackathon) | Learns how far to trust each classifier after 3, 5 and 10 detections, and combines them | Closest in method. This project measures and explains trust instead of building the best classifier |
| arXiv 2604.23792 | Studies classification histories on simulated data | This uses real Rubin alerts |
| arXiv 2510.12932 | Reports supernova and quasar contamination in Rubin candidate lists | This measures how long each false alarm lasts |
| caliperforge/rubin-alert-monitor | Checks several brokers' labels every day | This follows the same object through time |

The exact combination was not found in searches on 24 December 2026. The field is busy, so the README should say "I could not find", never "first" or "unique". Credit all three.

## What the feasibility check found

All from the public Fink API, which needed no key.

- 307 objects had a confirmed type. 232 were supernovae with at least one CATS label, and 130 had labels on three or more nights.
- Comparing alerts from software versions 9.5 and 9.7 only:

| First night with a label | Real supernovae | Known quasars and active galaxies |
|---|---|---|
| CATS says "SN-like" | 84 of 110 | 116 of 118 |
| SuperNNova score 0.5 or more | 85 of 110 | 118 of 118 |
| Both, at the score cuts in Fink's supernova filter | 33 of 110 | 99 of 118 |

- By night 5 the strict rule was about even (evidence ratio 0.99, 95% range 0.72 to 1.28), with only 22 supernovae left.

**Traps found on the way. The design has to handle each one.**

1. Software versions behave very differently. An early sample was 99% version 8.39.0 and gave a misleading result for stars. Never pool versions without checking.
2. The supernovae and quasars come from different parts of the sky and may differ in brightness, so some of the gap above may not be about object type at all.
3. "Night 1" above means the first labelled night inside the window. Some supernovae were already old by then.
4. The SIMBAD lookup returned "Fail" on recent objects. Treat "Fail" as missing, never as "not in the catalogue".
5. A galaxy match is not evidence against a supernova.
6. Most supernovae (83 of 109 in recent versions) lie outside the well-known deep fields. Quasars taken from those fields gave only 16 matched pairs, so controls must be found around each supernova.
7. In 88 of 209 supernovae the first labelled alert had negative flux: the object was already in the reference image, so it was not new. Keep only objects whose first labelled alert is positive.
8. Fink's real filter also uses quality cuts and other information. These numbers describe raw scores, not Fink's performance.

## Goals and limits

**Goals**
- A daily pipeline that recovers by itself after a failed day.
- A clear answer, with uncertainty, to "what is this label worth on night N?"
- A prediction that beats simple rules on later data, or a plain statement that it does not.
- A public page a recruiter understands in a minute.

**Not goals:** beating metaDEBASS, supernova subtypes, all brokers, real-time streaming.

**It has failed if** the result is really about sky position or software version, or if you cannot explain a part of it yourself.

**Fixed limits:** no spending, free tiers only. Nothing from the thesis. No files copied from rubin-alert-monitor, which has no licence.

## Approaches considered

| | Approach | For | Against |
|---|---|---|---|
| A | **Daily batch:** Python, Parquet, dbt and DuckDB, GitHub Actions | Free, easy to rerun, fits a few thousand objects | No streaming on show |
| B | Streaming: Kafka into a database that is always on | Shows Kafka | Needs a machine running all day, and the question only changes nightly |
| C | One notebook on a fixed download | Fastest | Shows no data engineering |

**Choice: A**, approved 24 December 2026. It fits the question and the budget. Kafka can be added later as a second way in, without changing anything downstream.

## How it works

```
Fink API -> Parquet store, 7 files -> dbt + DuckDB -> analysis -> static page
            (objects split evenly)    (tested tables)             (GitHub Pages)
```

**Objects followed**
- *Supernovae:* type confirmed by spectrum, from the TNS type that Fink attaches to alerts.
- *Known non-supernovae:* classified quasars and active galaxies in Milliquas, plus stars with a clear Gaia parallax (more than 5 times its error). Both are searched for within 0.5 degrees of each supernova, so the two groups share the same sky.

**Tables**

| Table | One row per | Notes |
|---|---|---|
| `stg_alerts` | alert | Types cleaned, "Fail" and -1 turned into missing, duplicates removed |
| `dim_object` | object | What it really is: supernova, quasar, star, other or unknown |
| `snap_object_kind` | object and period | dbt snapshot: confirmed types and catalogue matches can change later |
| `int_label_night` | object and night | Last label of the night, scores, software version, nights since first alert |
| `fct_label_change` | change of label | Old and new label, and whether the software version changed too |
| `mart_object_history` | object | First label, nights followed, how and when the label ended |

**Tests that must pass before publishing:** unique alert keys; every label code known; one label per night; one row per supernova; a new software version raises a warning; rerunning a day changes nothing.

Each run asks Fink for new supernovae, their neighbours, and one seventh of the known objects. Fink always returns an object's whole history, so a refresh replaces that object completely and a missed day repairs itself within a week.

**Storage:** the store stays private, in the GitHub Actions cache. Rubin calls its alerts [world public](https://rubinobservatory.org/for-scientists/data-products/alerts-and-brokers), but no licence was found for the scores Fink adds, so only counts, labels and results are published. If the cache is lost, the next run downloads everything again.

## The data science

Fixed on 24 December 2026, before the full download was looked at. The step 1 sample had already been seen, and it is part of the full data, so this is a plan made in advance but not a blind one.

**Who is counted.** Objects whose first labelled alert is usable: positive flux, and not software version 8.39.0. Each object has one label per night, the last one. "Night 3" means the third night with a label.

**Question 1: evidence ratio.** The share of supernovae with the label divided by the share of quasars (or stars) with it, on nights 1, 2, 3 and 5. A ratio of 1 means the label tells you nothing. Ranges are 95% intervals drawn from each group's possible true share (Jeffreys). It is repeated inside two brightness bands (20 to 21.5, and 21.5 to 23), because the supernovae are brighter.

**Question 2: time until the label changes.**
- *Changed its mind:* the label stops being "supernova-like" while the software version stays the same.
- *Software update:* the label stops on a night when the version also changed. This is counted separately, as a competing reason.
- *Still wrong:* neither has happened yet. These objects are kept as unfinished, not dropped.
- The result is the share of false alarms ended by each reason after each night (cumulative incidence). The same curve for real supernovae shows how often a right label is lost.

**Prediction.** On each night that a false alarm is still standing: will the label change at the next labelled night?
- Inputs known that night: both scores and how they have moved, brightness and its trend, band, nights and days so far.
- Split by date, 70% then 30%. An object used in training is never in the test.
- Compared with a constant rate, and with a "cheat" model that sees only sky position and date.
- It counts as a success only if its log loss beats both, with 95% ranges that exclude zero. Otherwise the page says it failed.
- It is scored once, on the first day the test period holds at least 20 label changes, and that answer is kept.

**Changes made after seeing the full data, 24 December 2026.** The ranges for question 1 first came from resampling objects, which gave a width of zero when every object in a group had the label. The minimum of 20 label changes was already in the code but not written here. The first full run had 7, so the prediction is waiting for data.

## Build steps

| Step | Result |
|---|---|
| 1. Fair-sample check | Done: 19 pairs, so the question was widened |
| 2. Ingest | `label_trust.ingest`: every known object refreshed weekly, safe to rerun |
| 3. Tables | dbt models and tests in `warehouse/` |
| 4. Analysis | Both questions, with ranges |
| 5. Prediction | Tested once on later dates, reported either way |
| 6. Page | Public page: both answers, one object's story, pipeline health |
| 7. Automation | Daily GitHub Actions run, switched on when the project is published |

## Left to you

- The project's public name ("Label Trust" is a placeholder).
- The look of the page, decided at step 7.
