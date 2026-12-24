# Label Trust

**[See the live page](https://abhinav343.github.io/label-trust/)**, updated daily.

When software says a new object in the sky is a supernova, should you believe it? And when it is wrong, how long does the wrong label last?

Every night the Rubin Observatory flags things that changed in the sky. Brokers such as [Fink](https://fink-broker.org/) run classifiers on them. This project follows objects whose real type is already known, and checks the classifier's answers against it, night by night.

## What it found (24 December 2026)

| | Result |
|---|---|
| Called a supernova on the first labelled night | 95 of 97 real supernovae, but also 441 of 495 known quasars |
| How much more often supernovae get the label | 1.09 times on night 1 (95% range 1.04 to 1.14), 1.32 times on night 5 (1.21 to 1.43) |
| Wrong labels on quasars taken back by the 10th labelled night | 32% (26% to 38%) |
| Right labels taken back | 2 of 95 supernovae |
| Can the end of a wrong label be predicted? | Not tested yet: 7 label changes in the test period, 20 needed |

So the first "supernova" label says almost nothing. A label that goes away is informative, and one that stays is not.

**Limits.** The supernovae are about 2.4 magnitudes brighter than the quasars, and only 19 fair pairs could be matched on brightness ([step 1](docs/step-1-result.md)). The comparison is repeated inside two brightness bands instead. The quasars are ones already in catalogues, standing in for those that are not.

## How it works

```
Fink API -> Parquet store -> dbt + DuckDB -> analysis -> web page
```

| Part | Where |
|---|---|
| Download, safe to rerun, repairs itself after a missed day | `src/label_trust/ingest.py` |
| Tables, history snapshot and data tests | `warehouse/` |
| Evidence ratio, and time to losing the label with competing reasons | `src/label_trust/analysis.py` |
| Prediction, scored once against a constant guess and a "cheat" model | `src/label_trust/predict.py` |
| Page, with its wording chosen from the numbers | `src/label_trust/page.py`, `page/template.html` |
| Daily run | `.github/workflows/daily.yml` |

The method was written down before the full data was looked at. That plan, and what changed afterwards, is in [docs/design.md](docs/design.md).

## Run it

You need [uv](https://docs.astral.sh/uv/). The first download takes about an hour.

```
uv run python -m label_trust.ingest
uv run python -m label_trust.warehouse
uv run python -m label_trust.report
uv run pytest
```

Then open `site/index.html`.

GitHub pauses scheduled runs in a public repository after 60 days without a commit. If the page stops updating, turn the workflow back on.

## Data and credit

- **Alerts:** Vera C. Rubin Observatory, through the [Fink](https://fink-broker.org/) broker ([Möller et al. 2021](https://doi.org/10.1093/mnras/staa3602)).
- **Classifiers:** CATS ([Fraga et al. 2024](https://doi.org/10.1051/0004-6361/202450370)) and SuperNNova ([Möller and de Boissière 2020](https://doi.org/10.1093/mnras/stz3312)).
- **True types:** the [Transient Name Server](https://www.wis-tns.org/) and the teams who report to it, Milliquas ([Flesch 2023](https://doi.org/10.21105/astro.2308.01505)) and Gaia DR3 ([Gaia Collaboration 2023](https://doi.org/10.1051/0004-6361/202243940)).
- **Related work:** [metaDEBASS](https://github.com/trivialTZ/rubin_hackathon), [rubin-alert-monitor](https://github.com/caliperforge/rubin-alert-monitor), [arXiv 2604.23792](https://arxiv.org/abs/2604.23792) and [arXiv 2510.12932](https://arxiv.org/abs/2510.12932).

This work was developed within the Fink community and made use of the Fink resources. Fink is supported by LSST-France and CNRS/IN2P3.

[CREDITS.md](CREDITS.md) has the full list, with the Rubin and Gaia acknowledgements, methods, software and fonts.

No licence was found for the scores Fink adds, so this repository publishes only labels, counts and results.
