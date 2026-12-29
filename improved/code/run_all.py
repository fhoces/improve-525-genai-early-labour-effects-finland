"""Run everything: made-up files, the chain with the 1000-draw bootstrap, the checks, the planted errors, a diagnostic.

  python3 code/run_all.py <inputs folder> [--out <folder>]

The inputs folder must hold california_prop99.csv (public, synthdid package). If it also holds
AIOE_CAIOE_theta_for_sharing.xlsx (the C-AIOE scores; not published by their authors), a diagnostic of group sizes is written.
On the real data, call code/pipeline.py with the payments file and the exposure file instead.
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "test"))
import make_fake  # noqa: E402
import pipeline   # noqa: E402
import checks     # noqa: E402
import run_mutations  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs")
    ap.add_argument("--out", default=os.path.join(HERE, "..", "out"))
    a = ap.parse_args()
    prop99 = os.path.join(a.inputs, "california_prop99.csv")
    if not os.path.exists(prop99):
        sys.exit(f"STOP: missing input {prop99}")
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    settings = os.path.join(HERE, "settings.json")

    with open(settings) as f:
        S = json.load(f)
    with open(os.path.join(out, "choices.tsv"), "w") as f:
        f.write("switch\tvalue\tplace in the paper\n")
        for k, v in S.items():
            if not k.startswith("_"):
                f.write(f"{k}\t{json.dumps(v['value'])}\t{v['place']}\n")

    fake = os.path.join(out, "fake")
    print("made-up files:", make_fake.make(fake, seed=7))
    res = pipeline.run(os.path.join(fake, "payments.csv"), os.path.join(fake, "exposure.csv"),
                       os.path.join(out, "fake_run"), settings)
    print(json.dumps(res, indent=1))
    ok1, lines1 = checks.run_checks(os.path.join(out, "fake_run"), fake, prop99)
    ok2, lines2 = run_mutations.main(fake, prop99, os.path.join(out, "mutations"))
    text = "\n".join(lines1 + ["", "Planted errors:"] + lines2) + "\n"
    open(os.path.join(out, "checks.txt"), "w").write(text)
    print(text)

    xl = os.path.join(a.inputs, "AIOE_CAIOE_theta_for_sharing.xlsx")
    if os.path.exists(xl):
        e = pipeline.load_exposure(xl)
        hi, lo = np.quantile(e.c_aioe, 0.9), np.quantile(e.c_aioe, 0.1)
        d = (f"Diagnostic, C-AIOE file (sheet data_ISCO08): {len(e)} four-digit codes with a score; deciles over all codes: "
             f"{int((e.c_aioe >= hi).sum())} at or above the 90th percentile ({hi:.4f}), {int((e.c_aioe <= lo).sum())} at or below "
             f"the 10th ({lo:.4f}). A third-party copy, not a file of the authors: a diagnostic only. The paper's 92 clusters do not tell apart the two readings of switch rank_universe.\n")
        open(os.path.join(out, "diagnostic_exposure.txt"), "w").write(d)
        print(d)
    sys.exit(0 if (ok1 and ok2) else 1)


if __name__ == "__main__":
    main()
