"""Checks of the chain. Printed targets live here only, never in code/.

C1  the SDID estimator on the public Proposition 99 panel against the estimate printed by Clarke et al. (2023), page 17
C2  the occupation-month panel equals the panel the generator wrote from its own people (exact, to a cent)
C3  the treated and control lists equal the generator's
C4  the treatment indicator equals the generator's (treated occupation and month from 2022-12)
C5  SDID on the made-up panel recovers the planted effects within 2 bootstrap standard errors (a check, never a result)
"""
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "code"))
from sdid import sdid_panel  # noqa: E402

PROP99_PRINTED = -15.60383   # Clarke, Pailanir, Athey and Imbens (2023), arXiv 2301.11859v3, page 17


def match(ours, target, must_round):
    """The frozen match rule: within 4 percent and the same direction; AND, when must_round (the number has one or two
    digits, or the band would also pass a wrong variant or no effect), it must round to the printed digits."""
    band = abs(ours - target) <= 0.04 * abs(target) and np.sign(ours) == np.sign(target)
    digits = len(str(target).split(".")[1]) if "." in str(target) else 0
    return band and (not must_round or round(ours, digits) == round(target, digits))


def c1_prop99(path):
    d = pd.read_csv(path, sep=";")
    Y = d.pivot(index="State", columns="Year", values="PacksPerCapita")
    tr = d.groupby("State").treated.max().reindex(Y.index).to_numpy().astype(bool)
    t_pre = int((d[d.treated == 1].Year.min() - Y.columns.min()))
    tau = sdid_panel(Y.to_numpy(float), tr, t_pre)
    # must_round is True: the 4 percent band (-16.23 to -14.98) also passes wrong variants of the estimator on the same data
    # (time weights not sparsified: -15.60366; no sparsification at all: -15.61051), so the estimate must round to the printed digits.
    return tau, PROP99_PRINTED, match(tau, PROP99_PRINTED, must_round=True)


def c2_panel(run_dir, fake_dir):
    a = pd.read_csv(os.path.join(run_dir, "occupation_month_panel.csv"), dtype={"occ": str})
    b = pd.read_csv(os.path.join(fake_dir, "truth_panel.csv"), dtype={"occ": str})
    m = a.merge(b, on=["occ", "month"], how="outer", suffixes=("", "_t"), indicator=True)
    both = m[m._merge == "both"]
    ok = (len(m) == len(both) and np.allclose(both.wage, both.wage_t, rtol=0, atol=0.005)
          and (both.employment == both.employment_t).all())
    return ok, f"{len(a)} rows ours, {len(b)} rows generator, {len(both)} matched, largest wage gap {np.abs(both.wage - both.wage_t).max():.4f}"


def c3_groups(run_dir, fake_dir):
    a = pd.read_csv(os.path.join(run_dir, "groups.csv"), dtype={"occ": str})[["occ", "group"]].sort_values("occ")
    b = pd.read_csv(os.path.join(fake_dir, "truth_groups.csv"), dtype={"occ": str}).sort_values("occ")
    ok = a.reset_index(drop=True).equals(b.reset_index(drop=True))
    return ok, f"ours {dict(a.group.value_counts())}, generator {dict(b.group.value_counts())}"


def c4_design(run_dir, fake_dir):
    a = pd.read_csv(os.path.join(run_dir, "design.csv"), dtype={"occ": str})
    g = pd.read_csv(os.path.join(fake_dir, "truth_groups.csv"), dtype={"occ": str})
    tr = set(g.occ[g.group == "treated"])
    expect = a.occ.isin(tr) & (a.month >= "2022-12")
    ok = bool((a.treat.astype(bool) == expect).all()) and a.occ.isin(g.occ).all() and a.occ.nunique() == len(g)
    return ok, f"{int(a.treat.sum())} treated occupation-months of {len(a)}"


def c5_recovery(run_dir, fake_dir):
    e = json.load(open(os.path.join(run_dir, "estimates.json")))
    t = json.load(open(os.path.join(fake_dir, "truth.json")))
    w, m = e["wage"], e["employment"]
    ok_w = abs(w["tau"] - t["wage_effect"]) <= 2 * w["se"]
    ok_e = abs(m["tau"] - t["employment_effect"]) <= 2 * m["se"]
    return ok_w and ok_e, (f"wage {w['tau']:.3f} (s.e. {w['se']:.3f}) against planted {t['wage_effect']}; "
                           f"employment {m['tau']:.3f} (s.e. {m['se']:.3f}) against planted {t['employment_effect']}")


def run_checks(run_dir, fake_dir, prop99, out_file=None):
    lines, all_ok = [], True
    tau, tgt, ok = c1_prop99(prop99)
    lines.append(f"C1 Prop 99 SDID: ours {tau:.5f}, printed {tgt}, gap {abs(tau - tgt):.5f} -> {'passed' if ok else 'FAILED'}")
    all_ok &= ok
    for name, f in (("C2 panel equals generator", c2_panel), ("C3 groups equal generator", c3_groups),
                    ("C4 treatment indicator", c4_design), ("C5 planted effects recovered", c5_recovery)):
        try:
            ok, msg = f(run_dir, fake_dir)
        except Exception as ex:  # a broken output is a failed check
            ok, msg = False, f"error: {ex}"
        lines.append(f"{name}: {msg} -> {'passed' if ok else 'FAILED'}")
        all_ok &= bool(ok)
    if out_file:
        open(out_file, "w").write("\n".join(lines) + "\n")
    return all_ok, lines


if __name__ == "__main__":
    ok, lines = run_checks(*sys.argv[1:4], out_file=sys.argv[4] if len(sys.argv) > 4 else None)
    print("\n".join(lines))
    sys.exit(0 if ok else 1)
