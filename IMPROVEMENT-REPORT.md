# Improvement report: early labour market effects of generative AI in Finland

| | |
|---|---|
| Study | Assessing Early Labor Market Effects of Generative AI: Evidence from Population Data |
| Authors | Antti Kauhanen and Petri Rouvinen, 2024 (working paper); 2025 (Applied Economics Letters) |
| Version used | ETLA Working Papers No 121, 19 November 2024, https://pub.etla.fi/ETLA-Working-Papers-121.pdf |
| Census score before | 2 of 6: method described in detail; no code or data published |
| Census score after | 3 of 6: code of ours from the paper's description, tested on made-up files; mark "our code, never run on the authors' data" |
| Date | 28 December 2026 |
| Done by | Claude Opus 5.5, under the census project's improvement protocol |
| Cost | 6.15 dollars at API list prices: 2.95 for the searches, the code and its checks and 3.20 for the second check and this repository |

## 1. Summary
The authors published no code and their data, the monthly Incomes Register of Statistics Finland, are not public. This repository adds code that goes from monthly earnings payments to the main estimate of the paper (Table 1, all occupations, wage level: 78.322 euros, s.e. 24.896) by synthetic difference-in-differences with the clustered bootstrap. The code was tested on made-up payment files and its estimator on a public panel; it has never run on the authors' data, so it cannot say whether 78.322 is reproduced.

## 2. What the authors published
The working paper (10 pages) describes the data, the exposure index, the treated and control groups, the periods and the estimator on pages 4 and 5. No code, data or supplement is linked from it or from the ETLA pages of the working paper and of the journal article (both checked on 28 December 2026). Searches on 28 December 2026 in DataCite (title, author names, DOI) and on GitHub (repositories by title and by author name) found nothing. Searches of 18 November 2026 in Zenodo, OSF and Harvard Dataverse found nothing. The journal article (Applied Economics Letters, June 2025) refused the script and was not read; its abstract reports no significant change in wages, so it may hold another estimate. This repository follows the working paper, the version that was scored.

## 3. What was improved
`improved/code/pipeline.py` turns one row per earnings payment (person, employer, month, TK-10 occupation code, income type, amount) into an occupation-month panel: total earnings of a person in a month summed over employers, the person counted once in the occupation of the largest payment, mean earnings per employee and number of employees in each four-digit occupation. It keeps occupations observed in all 68 months, attaches the C-AIOE exposure score of Pizzinelli et al. (2023), and forms the treated group (top 10 percent of occupations on the score) and the control group (bottom 10 percent). Pre-period January 2019 to November 2022, post-period December 2022 to August 2024.

`improved/code/sdid.py` is the synthetic difference-in-differences estimator of Arkhangelsky et al. (2021), written from that paper and from Clarke, Pailanir, Athey and Imbens (2023), the Stata command the authors used: unit and time weights with intercepts, the same regularization and Frank-Wolfe solver, the same sparsification of both sets of weights as the R package synthdid, and the clustered bootstrap over occupations (1000 draws, draws without a treated or a control unit drawn again).

`improved/code/make_fake.py` writes made-up payment files that look like the register as the paper describes it: five-character occupation codes, blank codes on some reports, pensions and benefits without an occupation, tax-exempt allowances on the employer's report, second jobs in other occupations, wages in two payments, and very unequal occupation sizes, so that small occupations miss months. It plants an effect of +78 euros on wages and none on employment.

Every choice the paper leaves open is a named switch in `improved/code/settings.json`, with its place in the paper.

## 4. How it was checked
All checks were run by the builder, on 28 December 2026, and again from a clean copy with the same results.
- The estimator on public data: on the California Proposition 99 panel it gives -15.603828 packs per capita, against -15.60383 printed by Clarke et al. (2023, page 17) and in Table 1 of Arkhangelsky et al. (2021). Passed: within 4 percent, same direction, and it rounds to the printed digits. The rounding is required here because the 4 percent band also passes wrong variants of the estimator (see the second check below).
- The panel: on the made-up files, the occupation-month panel (33,968 rows) equals, to the cent, the panel the generator wrote from its own people by a separate path. Passed.
- The groups and the treatment indicator equal the generator's (48 treated and 48 control occupations, 6,528 occupation-months). Passed.
- The planted effects: SDID gives 64.645 euros (bootstrap s.e. 21.833) against the planted +78, and 0.239 employees (s.e. 0.229) against the planted 0. Both within two standard errors. Passed. The gap to 78 is chance in this one made-up draw: the generator raises every treated occupation-month after the launch by exactly 78 euros, the same draw with no planted effect gives -13.36, and eight other draws give estimates from 46.5 to 99.3 (mean of the nine, 74.9). These are checks of the chain on made-up data, not results.
- Four planted errors, each caught by the check meant for it: pensions, benefits and allowances counted as earnings; a mean per payment instead of per person; the exposure matched on three digits; the post-period starting in January 2023. The second check planted four more, all caught: deciles over every code of the exposure file; the occupation of the smallest payment; time weights without an intercept; no sparsification (the last would have passed the earlier, looser Proposition 99 check).
- Not checked: anything on the real register. The bootstrap standard error has no public target (the Proposition 99 example has one treated unit, where the bootstrap does not apply).
- Second check (28 December 2026, a new agent): the first build did not sparsify the time weights, as the R package synthdid does. It gave -15.60366 on Proposition 99, inside the 4 percent band but not rounding to the printed -15.60383. The builder had then dropped the rounding condition from the check. That was wrong: the band also passes wrong variants (-15.60366 itself; -15.61051 with no sparsification), so the rule asks for the printed digits. Both the estimator and the check were corrected. On the made-up files the wage estimate moved from 64.699 (s.e. 21.826) to 64.645 (s.e. 21.833).

## 5. What it does not do
It does not reproduce 78.322: the register is private and the code never ran on it. It does not compute the C-AIOE index; it reads it from a file. It does not rebuild the employment estimate or the results for professionals and technicians, although the same code gives them with a filter on the first digit (the within-group median split of page 5 is not coded). The numbers it prints on made-up files are not results about Finland.

## 6. Choices the paper does not state
Each is a switch in `improved/code/settings.json`; the list with places in the paper is `improved/out/choices.tsv`.
- Earnings: wage income only; pensions, benefits and tax-exempt allowances left out (page 5: "all taxable earnings from employment relationships").
- A person's earnings in a month: summed over all employers. The person counts once, in the occupation of the largest single payment of the month (the main job; switch `occupation_of_person_month`).
- Payments without an occupation code: dropped.
- Occupation: the first four characters of the TK-10 code, read as the ISCO-08 code of the exposure file (page 4: TK-10 is the national version of ISCO).
- Wage: the mean monthly earnings per employee, in nominal euros (page 6: 78 euros is "about 2% of the average wage", a monthly mean). Employment: the number of distinct employees.
- Balanced panel: occupations observed in all 68 months. The printed N (6,256 = 92 occupations x 68 months) fits a balanced panel.
- Deciles: ranked among the occupations of the balanced panel that have a score (switch `rank_universe`). The other reading, cut-offs over every code of the exposure file applied to the occupations of the panel, is the value `exposure` of the same switch. The printed 92 clusters do not tell the two apart: under that reading only the occupations of the panel beyond the file's cut-offs count, and they can be fewer than the codes beyond the cut-offs in the file (on the made-up files the two readings give 96 and 91 clusters).
- Treated: score at or above the 90th percentile; control: at or below the 10th.
- Bootstrap seed 1213 (not stated; the example seed of Clarke et al.). Variance with divisor B, as in Algorithm 2 of Arkhangelsky et al. (2021).

## 7. How to get the data
- Incomes Register, monthly earnings payments with occupation codes: Statistics Finland, research use through its remote access system (FIONA) after an application and a fee. Not obtained.
- C-AIOE scores by four-digit ISCO-08 occupation, Pizzinelli et al. (2023), IMF Working Paper 23/216: the authors did not publish them. A file of the authors named "AIOE_CAIOE_theta_for_sharing.xlsx" circulates in a public third-party repository; it was used here only to count occupations, and it is not part of this repository.
- TK-10 occupation classification: public at Statistics Finland, https://www.stat.fi/en/luokitukset/ammatti/ammatti_1_20100101/
- California Proposition 99 panel (check of the estimator): synthdid package, https://github.com/synth-inference/synthdid, file data/california_prop99.csv.

## 8. How to run it
Python 3 with pandas, numpy and openpyxl. From the folder `improved/`, with `california_prop99.csv` (address in section 7) in `inputs/`: `python3 code/run_all.py inputs` writes the made-up files (about 150 MB, in `out/fake/`), runs the chain with 1000 bootstrap draws, the checks and the planted errors (about six minutes). On the real data: `python3 code/pipeline.py <payments.csv> <exposure.csv> <out folder>`.

## 9. Files
`improved/code/`: the chain, the estimator, the made-up files and the settings. `improved/test/`: the checks, with the one printed target (Proposition 99), and the planted errors. `improved/out/`: checks.txt, choices.tsv, and the estimates and groups on the made-up files. `improved/inputs/SOURCES.tsv`: the addresses of the inputs, which are not in this repository.

## Note of 29 December 2026: the 10 percent match rule

On 29 December 2026 the project lead changed the census project's match rule: a re-run number matches when it is within 10 percent of the printed number and in the same direction. The condition that it also round to the printed digits was dropped, and a printed bound is compared as the printed number. The rules for a match stated in this file are those in force when it was written (within 4 percent, and in some cases rounding to the printed digits). Under the new rule the level of this study, 3 of 6, does not change.
