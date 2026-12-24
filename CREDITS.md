# Credits

Label Trust is built on other people's telescopes, catalogues, classifiers and software. This page lists all of them.

## Alerts and labels

- **Vera C. Rubin Observatory** makes the alerts. [Ivezić et al. 2019](https://doi.org/10.3847/1538-4357/ab042c) describes the survey.
- **Fink** receives the alerts, adds the labels and catalogue matches, and shares them through its public API. [Möller et al. 2021](https://doi.org/10.1093/mnras/staa3602), [fink-broker.org](https://fink-broker.org/).
- **CATS**, the main classifier checked here. [Fraga et al. 2024](https://doi.org/10.1051/0004-6361/202450370).
- **SuperNNova**, the second classifier. [Möller and de Boissière 2020](https://doi.org/10.1093/mnras/stz3312), [code](https://github.com/supernnova/SuperNNova).

## True types

- **Supernovae:** the [Transient Name Server](https://www.wis-tns.org/), the official IAU service for reporting transients, and the many teams who took the spectra and reported their classifications there.
- **Quasars and active galaxies:** the Million Quasars catalogue (Milliquas). [Flesch 2023](https://doi.org/10.21105/astro.2308.01505).
- **Stars:** Gaia DR3 parallaxes. [Gaia Collaboration 2016](https://doi.org/10.1051/0004-6361/201629272) and [2023](https://doi.org/10.1051/0004-6361/202243940).

These types reach this project through the matches Fink adds to each alert.

## Acknowledgements these projects ask for

**Fink.** This work was developed within the Fink community and made use of the Fink resources. Fink is supported by LSST-France and CNRS/IN2P3.

**Rubin Observatory.** This material is based upon work supported in part by the National Science Foundation through Cooperative Agreements AST-1258333 and AST-2241526 and Cooperative Support Agreements AST-1202910 and 2211468 managed by the Association of Universities for Research in Astronomy (AURA), and the Department of Energy under Contract No. DE-AC02-76SF00515 with the SLAC National Accelerator Laboratory managed by Stanford University. Additional Rubin Observatory funding comes from private donations, grants to universities, and in-kind support from LSST-DA Institutional Members.

**Gaia.** This work has made use of data from the European Space Agency (ESA) mission Gaia (https://www.cosmos.esa.int/gaia), processed by the Gaia Data Processing and Analysis Consortium (DPAC, https://www.cosmos.esa.int/web/gaia/dpac/consortium). Funding for the DPAC has been provided by national institutions, in particular the institutions participating in the Gaia Multilateral Agreement.

Label Trust is an independent project. None of these organisations has reviewed or endorsed it.

## Related work

No code or data was taken from these. They cover nearby questions and helped shape this one.

- [metaDEBASS](https://github.com/trivialTZ/rubin_hackathon) learns how far to trust each classifier from the first few detections.
- [rubin-alert-monitor](https://github.com/caliperforge/rubin-alert-monitor) checks several brokers' labels every day.
- [Zhou et al., arXiv 2604.23792](https://arxiv.org/abs/2604.23792), on what classification histories can tell us.
- [Stevenson et al., arXiv 2510.12932](https://arxiv.org/abs/2510.12932), on picking out kilonova candidates in Rubin alerts.

## Methods

- Ranges for shares use the Jeffreys interval, reviewed in [Brown, Cai and DasGupta 2001](https://doi.org/10.1214/ss/1009213286).
- The share of labels ended by each reason uses the Aalen-Johansen estimator (Aalen and Johansen 1978, *Scandinavian Journal of Statistics*).

## Software and fonts

- [Python](https://www.python.org/), [pandas](https://pandas.pydata.org/), [NumPy](https://numpy.org/), [SciPy](https://doi.org/10.1038/s41592-019-0686-2), [scikit-learn](https://arxiv.org/abs/1201.0490), [Apache Arrow](https://arrow.apache.org/) and [Requests](https://requests.readthedocs.io/)
- [DuckDB](https://duckdb.org/), [dbt](https://www.getdbt.com/) and [dbt-duckdb](https://github.com/duckdb/dbt-duckdb)
- [uv](https://docs.astral.sh/uv/) and [pytest](https://pytest.org/)
- Fonts: [Big Shoulders Display](https://fonts.google.com/specimen/Big+Shoulders) by Patric King and [Libre Franklin](https://fonts.google.com/specimen/Libre+Franklin) by Impallari Type, both under the SIL Open Font License
- Hosting and daily runs: GitHub Pages and GitHub Actions
