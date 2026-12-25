"""Ask the game for its own list of script effects, triggers and links, and keep it in .run/docs.

    python tools/script_docs.py
    python tools/script_docs.py dump_data_types     functions for texts and debug_log

The command needs the interface, so the game runs with graphics for a month (about 3 minutes).
"""
import shutil
import sys

import build
import fast_ticks
import segment
from paths import MOD_DIR, RUN_DIR, USERDIR

DOCS = RUN_DIR / "docs"


def main(command="script_docs"):
    target = build.build("fu_fast")
    for rel, text in fast_ticks.generate(command).items():
        build.write(target, rel, text.encode("utf-8"))
    print(segment.run("script_docs", ["fu_fast"], 1, graphics=True, limit_s=900))
    build.build("fu_fast")
    DOCS.mkdir(exist_ok=True)
    found = [*USERDIR.rglob("data_types*.txt")] + [f for f in USERDIR.rglob("*.log") if f.stem in ("effects", "triggers", "event_targets", "on_actions",
                                                               "modifiers", "event_scopes", "custom_localization")]
    for f in found:
        shutil.copy2(f, DOCS)
    print("copied", [f.name for f in found], "to", DOCS)


if __name__ == "__main__":
    main(*sys.argv[1:])
