"""Planted errors that the checks must catch (log/frozen.txt, point 5).

  python3 test/run_mutations.py <made-up folder> <prop99 csv> <work folder>

M1 wrong filter: pensions, benefits and allowances kept as earnings          -> C2 must fail
M2 wrong aggregation: mean per payment instead of per person                  -> C2 must fail
M3 wrong merge key: exposure matched on 3 digits (mean of the 4-digit scores) -> C3 must fail
M4 wrong window: the post period starts in 2023-01                            -> C4 must fail
"""
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "code"))
sys.path.insert(0, HERE)
import pipeline  # noqa: E402
import checks    # noqa: E402

SETTINGS = os.path.join(HERE, "..", "code", "settings.json")


def settings_with(work, tag, **changes):
    s = json.load(open(SETTINGS))
    for k, v in changes.items():
        s[k]["value"] = v
    p = os.path.join(work, f"settings_{tag}.json")
    json.dump(s, open(p, "w"))
    return p


def m2_person_months(pay, S):
    pay = pay[pay.income_type.isin(S["wage_income_types"]) & pay.pay_month.isin(pipeline.months(S))]
    pay = pay[pay.occupation_tk10.notna() & (pay.occupation_tk10.str.strip() != "")].copy()
    pay["occ"] = pay.occupation_tk10.str[:4]
    return pay.rename(columns={"amount_eur": "earnings"})[["person_id", "pay_month", "earnings", "occ"]]


def m3_groups(panel, expo, S):
    T = len(pipeline.months(S))
    n = panel.groupby("occ").month.nunique()
    occ = pd.DataFrame({"occ": sorted(n[n == T].index)})
    e3 = expo.assign(k=expo.occ.str[:3]).groupby("k", as_index=False).c_aioe.mean()
    occ = occ.assign(k=occ.occ.str[:3]).merge(e3, on="k").drop(columns="k")
    hi, lo = np.quantile(occ.c_aioe, 0.9), np.quantile(occ.c_aioe, 0.1)
    occ["group"] = np.where(occ.c_aioe >= hi, "treated", np.where(occ.c_aioe <= lo, "control", ""))
    return occ[occ.group != ""].reset_index(drop=True), {"hi": hi, "lo": lo, "n_balanced_scored": len(occ)}


def main(fake, prop99, work):
    os.makedirs(work, exist_ok=True)
    pay, expo = os.path.join(fake, "payments.csv"), os.path.join(fake, "exposure.csv")
    plans = [
        ("M1 wrong filter", "C2", settings_with(work, "M1", wage_income_types=["wage", "allowance_tax_exempt", "pension", "benefit"]), None),
        ("M2 per payment", "C2", SETTINGS, ("person_months", m2_person_months)),
        ("M3 3-digit key", "C3", SETTINGS, ("groups", m3_groups)),
        ("M4 window 2023-01", "C4", settings_with(work, "M4", first_post_month="2023-01"), None),
    ]
    lines, all_caught = [], True
    for name, must_fail, sett, patch in plans:
        saved = None
        if patch:
            saved = getattr(pipeline, patch[0]); setattr(pipeline, patch[0], patch[1])
        out = os.path.join(work, name.split()[0])
        try:
            pipeline.run(pay, expo, out, sett, reps=5)
        except SystemExit as ex:
            lines.append(f"{name}: the chain stopped ({ex})")
        finally:
            if saved:
                setattr(pipeline, patch[0], saved)
        res = {}
        for c, f in (("C2", checks.c2_panel), ("C3", checks.c3_groups), ("C4", checks.c4_design)):
            try:
                res[c] = f(out, fake)[0]
            except Exception:
                res[c] = False
        caught = not res[must_fail]
        all_caught &= caught
        lines.append(f"{name}: C2 {'pass' if res['C2'] else 'FAIL'}, C3 {'pass' if res['C3'] else 'FAIL'}, "
                     f"C4 {'pass' if res['C4'] else 'FAIL'} -> {must_fail} {'caught it' if caught else 'DID NOT CATCH IT'}")
    return all_caught, lines


if __name__ == "__main__":
    ok, lines = main(*sys.argv[1:4])
    print("\n".join(lines))
    sys.exit(0 if ok else 1)
