# Improvement of "Assessing Early Labor Market Effects of Generative AI: Evidence from Population Data" (Kauhanen and Rouvinen)

ETLA Working Papers No 121, 19 November 2024.

**What was improved, and how it was checked: see the report, [IMPROVEMENT-REPORT.md](IMPROVEMENT-REPORT.md).**

This repository holds one improvement made by the census of quantitative analyses of AI and the US economy: Python code, written from the paper
by the census project, that goes from monthly earnings payments to the synthetic difference-in-differences estimate of Table 1 (all occupations,
wage level), with a check of the estimator on public data and tests on made-up files. It has never run on the authors' data. Everything is in
`improved/`. It holds none of the authors' materials and no input data.

## Where to get the original materials

- **The paper**: https://pub.etla.fi/ETLA-Working-Papers-121.pdf. The authors published no code and no data. Section 2 of the report lists the
  places searched.
- **Incomes Register, monthly earnings payments with occupation codes**: confidential, Statistics Finland, research use through its remote
  access system (FIONA) after an application.
- **C-AIOE exposure scores** of Pizzinelli et al. (2023), IMF Working Paper 23/216: not published by their authors. A table with the columns
  `isco08` and `c_aioe` is needed.
- **TK-10 occupation classification** (public): https://www.stat.fi/en/luokitukset/ammatti/ammatti_1_20100101/
- **California Proposition 99 panel** (public, check of the estimator): https://github.com/synth-inference/synthdid, file
  `data/california_prop99.csv`.

## Running

Python 3 with pandas, numpy and openpyxl. From `improved/`, with `california_prop99.csv` in `inputs/`:

    python3 code/run_all.py inputs      # made-up files, the chain, the checks and the planted errors, about six minutes

On the confidential data: `python3 code/pipeline.py <payments.csv> <exposure.csv> <out folder>`. The open choices are switches in
`improved/code/settings.json`.
