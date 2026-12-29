# Kauhanen and Rouvinen (2024): code written from the paper

The authors published no code and no data. This folder holds code written from pages 4 and 5 of ETLA Working Paper 121 for the chain behind
Table 1 (all occupations), ready to run on the monthly Incomes Register payments, plus checks. What was done and how it was checked:
[../IMPROVEMENT-REPORT.md](../IMPROVEMENT-REPORT.md).

## What each file does

- `code/pipeline.py`: payments to person-months (wage income, summed over employers, occupation of the largest payment), to the
  occupation-month panel (mean earnings per employee, number of employees), the balanced panel, the top and bottom deciles of the C-AIOE
  score, and the SDID estimates with the clustered bootstrap. Writes `occupation_month_panel.csv`, `groups.csv`, `design.csv`, `estimates.json`.
- `code/sdid.py`: the synthetic difference-in-differences estimator and its clustered bootstrap.
- `code/settings.json`: every choice the paper leaves open, with its place in the paper.
- `code/make_fake.py`: made-up payment and exposure files with a planted wage effect of +78 euros, and the generator's own panel and groups.
- `code/run_all.py`: runs all of the above, the checks and the planted errors; writes `out/checks.txt` and `out/choices.tsv`.
- `test/checks.py`: the checks (Proposition 99 against the printed estimate; panel, groups and treatment equal to the generator's; planted effects
  recovered). `test/run_mutations.py`: four planted errors that the checks must catch.

## Input layout

- Payments (CSV): `person_id`, `employer_id`, `pay_month` (YYYY-MM), `occupation_tk10` (text, may be blank), `income_type` (`wage` for
  earnings), `amount_eur`.
- Exposure (CSV, or an .xlsx with sheet `data_ISCO08`): `isco08`, `c_aioe`.
