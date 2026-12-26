"""Take vanilla content out one category at a time and start the game after each step (PLAN 2.5).

    python tools/removal.py                 all steps, about a minute each
    python tools/removal.py --from 3        go on from step 3

Step N removes the first N categories of mod_src/common/vanilla.yaml. The results are in .run/results/removal_N_NAME;
"python tools/validate.py errorlog" checks them. At the end the full build is back in place.
"""
import argparse
import json

import build
import segment
import simscript
import vanilla
from paths import RESULTS

MONTHS = 13                                     # a save is only possible from the second year


def steps():
    """[(run name, categories removed)]"""
    names = list(vanilla.settings()["categories"])
    return [(f"removal_{i}_{name}", names[:i]) for i, name in enumerate(names, 1)]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--from", type=int, default=1, dest="first")
    a = p.parse_args()
    try:
        for name, categories in steps()[a.first - 1:]:
            build.build("fu_sim", categories=categories)
            summary = segment.run(name, ["fu_sim"], MONTHS, saves=str(simscript.calendar()[0] + 1), interval=10, limit_s=900,
                                  options=["-seed", "4242"])
            summary["stamp"] = vanilla.generate(categories)["stamp"]
            (RESULTS / name / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
            print(name, summary["state"], summary["total_s"], "s", flush=True)
            if summary["state"] != "exited":
                raise SystemExit("the game did not get through this step")
    finally:
        build.build("fu_sim")


if __name__ == "__main__":
    main()
