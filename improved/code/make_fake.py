"""Made-up stand-in for the private monthly earnings payments of the Finnish Incomes Register, and a made-up exposure file.

  python3 code/make_fake.py <out folder> [--seed 7] [--n-occ 500]

Nothing here is real data. The files only look like the real ones as the paper and the public descriptions of the register
describe them: one row per earnings payment, person and employer pseudonyms, a payment month, a five-character TK-10
occupation code (blank on some reports), an income type, an amount in euros. Pensions and benefits carry no occupation;
tax-exempt allowances are reported on the employer's report with the occupation. Some people have a second job in another
occupation; some main wages come in two payments. Occupation sizes are very unequal, so small occupations miss months.

The generator also writes, by its own path from the people it drew (never from the payment rows):
  truth_panel.csv   occupation-month mean earnings per employee and number of employees, under the frozen choices
  truth_groups.csv  treated (top decile of the made-up score) and control (bottom decile) among balanced occupations
  truth.json        the planted effects: wage +78 euros in treated occupations from 2022-12, employment 0
"""
import argparse
import json
import os

import numpy as np
import pandas as pd

MONTHS = [str(p) for p in pd.period_range("2019-01", "2024-08", freq="M")]
FIRST_POST = MONTHS.index("2022-12")
WAGE_EFFECT = 78.0


def make(out, seed=7, n_occ=500):
    rng = np.random.default_rng(seed)
    os.makedirs(out, exist_ok=True)
    # occupation codes: 4 digits, first digit 1 to 9, unique
    codes = set()
    while len(codes) < n_occ:
        codes.add(f"{rng.integers(1, 10)}{rng.integers(1, 7)}{rng.integers(1, 10)}{rng.integers(1, 10)}")
    occ4 = np.array(sorted(codes))
    # made-up exposure: like the real file (mean 4.48, sd 0.48); 3 percent of data occupations have no score;
    # the file also lists 60 codes that never appear in the data
    score = np.round(rng.normal(4.48, 0.48, n_occ), 6)
    has_score = rng.random(n_occ) > 0.03
    extra = set()
    while len(extra) < 60:
        c = f"{rng.integers(1, 10)}{rng.integers(1, 7)}{rng.integers(1, 10)}{rng.integers(1, 10)}"
        if c not in codes:
            extra.add(c)
    expo = pd.DataFrame({"isco08": np.concatenate([occ4[has_score], sorted(extra)]).astype(int),
                         "c_aioe": np.concatenate([score[has_score], np.round(rng.normal(4.48, 0.48, 60), 6)])})
    expo.sort_values("isco08").to_csv(os.path.join(out, "exposure.csv"), index=False)

    # five-character national codes: one to three per four-digit occupation
    sub = {o: [o + str(d) for d in rng.choice(10, rng.integers(1, 4), replace=False)] for o in occ4}
    size = np.maximum(1, np.round(np.exp(rng.normal(3.3, 1.3, n_occ)))).astype(int)
    base_wage = np.exp(rng.normal(np.log(3700), 0.25, n_occ))
    trend = rng.normal(0.0018, 0.0006, n_occ)

    # people: a pool per occupation, each active in a month with probability 0.77
    rows = []
    pid = 0
    for j, o in enumerate(occ4):
        pool = int(np.ceil(size[j] * 1.3))
        ids = np.arange(pid, pid + pool); pid += pool
        person_wage = base_wage[j] * np.exp(rng.normal(0, 0.3, pool))
        subcode = rng.choice(sub[o], pool)
        employer = rng.integers(0, 40000, pool)
        for t, m in enumerate(MONTHS):
            act = rng.random(pool) < 0.77
            k = int(act.sum())
            if k == 0:
                continue
            season = 1.0 + (0.35 if m.endswith("-06") else 0.0) + (0.08 if m.endswith("-12") else 0.0)
            w = person_wage[act] * np.exp(trend[j] * t) * season * np.exp(rng.normal(0, 0.05, k))
            rows.append(pd.DataFrame({"pid": ids[act], "t": t, "j": j, "sub": subcode[act], "emp": employer[act],
                                      "main": np.round(w, 2)}))
    pm = pd.concat(rows, ignore_index=True)
    n = len(pm)
    pm["blank"] = rng.random(n) < 0.01          # report without an occupation: whole person-month
    pm["two_pay"] = rng.random(n) < 0.3          # main wage in two payments
    pm["second"] = rng.random(n) < 0.08          # a second job in another occupation
    pm["second_j"] = rng.integers(0, n_occ, n)
    pm.loc[pm.second_j == pm.j, "second"] = False
    pm["second_amt"] = np.round(pm.main * rng.uniform(0.05, 0.4, n), 2)
    pm["allow"] = rng.random(n) < 0.15           # tax-exempt allowance on the employer's report
    pm["allow_amt"] = np.round(rng.uniform(40, 600, n), 2)
    pm["pension"] = rng.random(n) < 0.05
    pm["benefit"] = rng.random(n) < 0.03

    # balanced occupations and groups, from the people (an occupation-month exists when one person has a non-blank report)
    vis = pm[~pm.blank]
    cnt = vis.groupby("j").t.nunique()
    bal = np.array(sorted(cnt[cnt == len(MONTHS)].index))
    bal = bal[has_score[bal]]
    s = score[bal]
    hi, lo = np.quantile(s, 0.9), np.quantile(s, 0.1)
    treated_j = set(bal[s >= hi]); control_j = set(bal[s <= lo])
    # planted effect: +78 euros on the main wage of everyone in a treated occupation after the launch
    eff = pm.j.isin(treated_j) & (pm.t >= FIRST_POST)
    pm.loc[eff, "main"] = np.round(pm.loc[eff, "main"] + WAGE_EFFECT, 2)

    # truth panel, from the person-months (main occupation, main plus second job)
    v = pm[~pm.blank].copy()
    v["earn"] = v.main + np.where(v.second, v.second_amt, 0.0)
    tp = v.groupby(["j", "t"]).agg(wage=("earn", "mean"), employment=("pid", "nunique")).reset_index()
    tp["occ"] = occ4[tp.j]; tp["month"] = np.array(MONTHS)[tp.t]
    tp[["occ", "month", "wage", "employment"]].to_csv(os.path.join(out, "truth_panel.csv"), index=False)
    tg = pd.DataFrame({"occ": [occ4[j] for j in sorted(treated_j | control_j)],
                       "group": ["treated" if j in treated_j else "control" for j in sorted(treated_j | control_j)]})
    tg.to_csv(os.path.join(out, "truth_groups.csv"), index=False)

    # payment rows
    P = []
    pers = "P" + pm.pid.astype(str).str.zfill(8)
    emp = "E" + pm.emp.astype(str).str.zfill(6)
    occ_main = pm["sub"].where(~pm.blank, "")
    mon = np.array(MONTHS)[pm.t]
    first = np.where(pm.two_pay, np.round(pm.main * 0.85, 2), pm.main)
    P.append(pd.DataFrame({"person_id": pers, "employer_id": emp, "pay_month": mon, "occupation_tk10": occ_main,
                           "income_type": "wage", "amount_eur": first}))
    m2 = pm.two_pay.to_numpy()
    P.append(pd.DataFrame({"person_id": pers[m2], "employer_id": emp[m2], "pay_month": mon[m2], "occupation_tk10": occ_main[m2],
                           "income_type": "wage", "amount_eur": np.round(pm.main[m2] - first[m2], 2)}))
    m3 = pm.second.to_numpy()
    sec_code = np.array([sub[occ4[j]][0] for j in pm.second_j[m3]], dtype=object)
    sec_code[pm.blank[m3].to_numpy()] = ""
    P.append(pd.DataFrame({"person_id": pers[m3], "employer_id": "E" + pd.Series(rng.integers(0, 40000, m3.sum())).astype(str).str.zfill(6).to_numpy(),
                           "pay_month": mon[m3], "occupation_tk10": sec_code, "income_type": "wage", "amount_eur": pm.second_amt[m3]}))
    m4 = pm.allow.to_numpy()
    P.append(pd.DataFrame({"person_id": pers[m4], "employer_id": emp[m4], "pay_month": mon[m4], "occupation_tk10": occ_main[m4],
                           "income_type": "allowance_tax_exempt", "amount_eur": pm.allow_amt[m4]}))
    for col, typ, amt in (("pension", "pension", 1600), ("benefit", "benefit", 700)):
        mk = pm[col].to_numpy()
        P.append(pd.DataFrame({"person_id": pers[mk], "employer_id": "", "pay_month": mon[mk], "occupation_tk10": "",
                               "income_type": typ, "amount_eur": np.round(amt * np.exp(rng.normal(0, 0.3, mk.sum())), 2)}))
    pay = pd.concat(P, ignore_index=True).sort_values(["pay_month", "person_id", "employer_id"], kind="stable")
    pay.to_csv(os.path.join(out, "payments.csv"), index=False)
    truth = {"wage_effect": WAGE_EFFECT, "employment_effect": 0.0, "n_payments": int(len(pay)),
             "n_balanced_scored": int(len(bal)), "n_treated": len(treated_j), "n_control": len(control_j), "seed": seed}
    json.dump(truth, open(os.path.join(out, "truth.json"), "w"), indent=1)
    return truth


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--seed", type=int, default=7); ap.add_argument("--n-occ", type=int, default=500)
    a = ap.parse_args()
    print(json.dumps(make(a.out, a.seed, a.n_occ), indent=1))
