# Label Trust: design

Status: approved 24 December 2026. Nothing is built yet.

## The question

When an automatic classifier says a new object in the sky is a supernova, how much should you believe it, and how does that change night by night?

**Why it matters.** The Rubin Observatory sends out far more alerts than telescopes can follow up. Acting on a wrong label wastes telescope time. The same problem exists wherever an early automatic flag gets revised later, such as fraud alerts or fault warnings.

**Why this project.** It should show data engineering (a pipeline that runs every day and is tested) and data science (honest inference with small, biased samples) in one piece of work that you can explain in an interview.

## What is already out there

| Work | What it does | How this differs |
|---|---|---|
| metaDEBASS (trivialTZ/rubin_hackathon) | Learns how far to trust each classifier after 3, 5 and 10 detections, and combines them | Closest in method. This project measures and explains trust instead of building the best classifier |
| arXiv 2604.23792 | Studies classification histories on simulated data | This uses real Rubin alerts |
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
- A model that beats simple rules on later data, or a plain statement that it does not.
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
Fink API -> raw Parquet, one file per night -> dbt + DuckDB -> model -> static page
             (never edited)                    (tested tables)          (GitHub Pages)
```

**Objects followed**
- *Supernovae:* type confirmed by spectrum, from the TNS type that Fink attaches to alerts.
- *Known non-supernovae:* classified quasars and active galaxies in Milliquas, plus stars with a clear Gaia parallax (more than 5 times its error). Both are searched for within 0.5 degrees of each supernova, so the two groups share the same sky.

**Tables**

| Table | One row per | Notes |
|---|---|---|
| `stg_alerts` | alert | Types cleaned, "Fail" and -1 turned into missing, duplicates removed |
| `snap_object_truth` | object and period | dbt snapshot: confirmed types and catalogue matches can change later |
| `int_label_night` | object and night | Last label of the night, scores, software version, nights since first alert |
| `fct_label_change` | change of label | Old and new label, and whether the software version changed too |
| `mart_trust_by_night` | classifier, night, version group | Counts, evidence ratio and its range |

**Tests that must pass before publishing:** unique alert keys; every label code known; no night missing without a logged reason; a new software version raises a warning; rerunning a day changes nothing.

**Storage:** monthly Parquet files attached to a GitHub release, so the repository stays small. Check Fink's data terms before publishing raw rows. If they are unclear, publish only counts.

## The data science

1. **Evidence ratio by night.** How often real supernovae get the label, divided by how often non-supernovae get it. 1 means the label tells you nothing. Unlike accuracy, it does not depend on how common supernovae are in the sample. Ranges come from resampling whole objects, not alerts.
2. **Fair comparison.** Same software versions, then matched on sky field, brightness and number of detections. Report before and after matching.
3. **Time until a label settles.** Survival analysis, because many objects are still being watched and their final label is unknown.
4. **Trust model.** The chance an object is a supernova, using only what was known by night N. Start with logistic regression, then try gradient boosting.
   - Inputs: scores so far, how much they have moved, number of label changes, brightness trend, nights seen.
   - Test on later months than the training data, with no object in both.
   - Compare with the raw label, Fink's two-score rule, and a **"cheat" model that sees only sky position and date**. If the cheat model does as well, the result is not real.
   - Check calibration: of the objects given 70%, about 70% should be supernovae. This holds only for the sample's mix, so also show results for a realistic, much lower share of supernovae.

## Build steps

Each step ends in something that can be shown, and is reviewed before the next.

| Step | You build | Done when |
|---|---|---|
| 1. **Fair-sample check** | A script that pairs each supernova with a known star or quasar nearby, on the same version, band and brightness, and counts the pairs | You have the count, and the decision below is made |
| 2. Ingest | Pull one night, save Parquet, safe to rerun | Two runs give the same file |
| 3. Tables | dbt staging, night labels, changes, tests | `dbt build` passes; one object checked by hand |
| 4. First result | Evidence ratio by night, with ranges | You can explain the chart without notes |
| 5. Automation | Daily GitHub Actions run, backfill, failure alert | Seven days in a row, including a recovered failure |
| 6. Model | Baselines, cheat model, trust model | Tested once on held-out months, result written up either way |
| 7. Page | Public page: the answer, one object's story, pipeline health | Someone outside astronomy can say what it found |

**Decision after step 1.** Continue as designed with at least 40 matched pairs. With 20 to 39, keep steps 2 to 5 and drop the trust model until more objects are confirmed. Below 20, change the question before building further. These cut-offs are judgement calls, not calculated ones.

## Left to you

- The project's public name ("Label Trust" is a placeholder).
- The look of the page, decided at step 7.
