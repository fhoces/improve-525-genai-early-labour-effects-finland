"""From monthly earnings payments to the SDID estimates of Table 1 (all occupations) of Kauhanen and Rouvinen (ETLA WP 121, 2024).

  python3 code/pipeline.py <payments.csv> <exposure.csv|.xlsx> <out folder> [--settings code/settings.json] [--reps N]

payments: one row per earnings payment, columns person_id, employer_id, pay_month (YYYY-MM), occupation_tk10 (text, may be
blank), income_type, amount_eur. exposure: columns isco08 and c_aioe (an .xlsx is read from its sheet data_ISCO08).
Every choice the paper leaves open is a switch in the settings file.
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sdid import sdid_panel, bootstrap_se  # noqa: E402


def load_settings(path):
    with open(path) as f:
        return {k: v["value"] for k, v in json.load(f).items() if not k.startswith("_")}


def load_payments(path):
    if not os.path.exists(path):
        sys.exit(f"STOP: payments file not found: {path}")
    return pd.read_csv(path, dtype={"person_id": str, "employer_id": str, "pay_month": str,
                                    "occupation_tk10": str, "income_type": str, "amount_eur": float})


def load_exposure(path):
    if not os.path.exists(path):
        sys.exit(f"STOP: exposure file not found: {path}")
    e = pd.read_excel(path, sheet_name="data_ISCO08") if path.endswith(".xlsx") else pd.read_csv(path)
    e = e[["isco08", "c_aioe"]].dropna()
    e = e[e.isco08 >= 1000]
    e["occ"] = e.isco08.astype(int).astype(str).str.zfill(4)
    return e[["occ", "c_aioe"]]


def months(S):
    return [str(p) for p in pd.period_range(S["first_month"], S["last_month"], freq="M")]


def person_months(pay, S):
    pay = pay[pay.income_type.isin(S["wage_income_types"])].copy()
    pay = pay[pay.pay_month.isin(months(S))]
    if S["missing_occupation"] == "drop":
        pay = pay[pay.occupation_tk10.notna() & (pay.occupation_tk10.str.strip() != "")]
    pay["occ"] = pay.occupation_tk10.str[: S["occ_digits"]]
    # earnings of a person in a month, summed over all employers and payments
    tot = pay.groupby(["person_id", "pay_month"], as_index=False).amount_eur.sum().rename(columns={"amount_eur": "earnings"})
    # occupation of the person-month: the one on the largest payment (ties: first in sort order)
    main = (pay.sort_values(["person_id", "pay_month", "amount_eur", "occ"], ascending=[True, True, False, True])
               .drop_duplicates(["person_id", "pay_month"])[["person_id", "pay_month", "occ"]])
    return tot.merge(main, on=["person_id", "pay_month"], validate="one_to_one")


def occupation_panel(pm, S):
    g = pm.groupby(["occ", "pay_month"])
    out = pd.DataFrame({"wage": g.earnings.mean(), "employment": g.person_id.nunique()}).reset_index()
    return out.rename(columns={"pay_month": "month"})


def groups(panel, expo, S):
    """Balanced panel, scores attached, and the treated (top decile) and control (bottom decile) occupations."""
    T = len(months(S))
    n = panel.groupby("occ").month.nunique()
    keep = n[n == T].index if S["balance"] == "drop_incomplete" else n.index
    occ = pd.DataFrame({"occ": sorted(keep)}).merge(expo, on="occ", how="inner")
    base = occ if S["rank_universe"] == "panel" else expo
    hi = np.quantile(base.c_aioe, S["top_quantile"])
    lo = np.quantile(base.c_aioe, S["bottom_quantile"])
    occ["group"] = np.where(occ.c_aioe >= hi, "treated", np.where(occ.c_aioe <= lo, "control", ""))
    return occ[occ.group != ""].reset_index(drop=True), {"hi": float(hi), "lo": float(lo), "n_balanced_scored": len(occ)}


def design(panel, grp, S):
    ms = months(S)
    p = panel[panel.occ.isin(grp.occ)]
    t_pre = ms.index(S["first_post_month"])
    mats = {}
    for y in ("wage", "employment"):
        w = p.pivot(index="occ", columns="month", values=y).reindex(index=grp.occ, columns=ms)
        if w.isna().any().any():
            sys.exit("STOP: the panel of the two groups is not balanced")
        mats[y] = w.to_numpy(float)
    treated = (grp.group == "treated").to_numpy()
    long = p.assign(treat=lambda d: d.occ.isin(grp.occ[grp.group == "treated"]) & (d.month >= S["first_post_month"]))
    return mats, treated, t_pre, long


def run(payments, exposure, outdir, settings, reps=None):
    S = load_settings(settings)
    reps = S["bootstrap_reps"] if reps is None else reps
    os.makedirs(outdir, exist_ok=True)
    pm = person_months(load_payments(payments), S)
    panel = occupation_panel(pm, S)
    panel.to_csv(os.path.join(outdir, "occupation_month_panel.csv"), index=False)
    grp, cut = groups(panel, load_exposure(exposure), S)
    grp.to_csv(os.path.join(outdir, "groups.csv"), index=False)
    mats, treated, t_pre, long = design(panel, grp, S)
    long[["occ", "month", "treat"]].to_csv(os.path.join(outdir, "design.csv"), index=False)
    res = {"n_obs": int(len(long)), "n_clusters": int(len(grp)), "n_treated": int(treated.sum()),
           "n_control": int((~treated).sum()), "t_pre": t_pre, "t_post": len(months(S)) - t_pre, "cutoffs": cut, "reps": reps}
    for y, Y in mats.items():
        tau = sdid_panel(Y, treated, t_pre)
        se, _ = bootstrap_se(Y, treated, t_pre, reps=reps, seed=S["seed"])
        res[y] = {"tau": tau, "se": se, "mean_outcome": float(Y.mean())}
    with open(os.path.join(outdir, "estimates.json"), "w") as f:
        json.dump(res, f, indent=1)
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("payments"); ap.add_argument("exposure"); ap.add_argument("out")
    ap.add_argument("--settings", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.json"))
    ap.add_argument("--reps", type=int, default=None)
    a = ap.parse_args()
    print(json.dumps(run(a.payments, a.exposure, a.out, a.settings, a.reps), indent=1))
