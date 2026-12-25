# Fantasia Universalis: work plan

Based on [SPEC.md](SPEC.md) version 0.5. Approved 25.12.2026.

**How to use it**

- Tick a stage only after its command has passed.
- 🎮 means the stage needs the game. Claude launches it automatically; the author steps in only if desktop control fails or Steam asks for a sign-in. The command then checks the log or save.
- Before a stage, read [DEVELOPMENT_NOTES.md](DEVELOPMENT_NOTES.md) and [KNOWN_ISSUES.md](KNOWN_ISSUES.md). After it, add what was learned.
- Commands run from the project root. The scripts do not exist yet: each is built in the stage that first uses it.
- A new milestone starts after the previous one is accepted.

## M0. Test the assumptions

- [x] **0.1 Project skeleton**
  - Result: folders from SPEC 10.1, a git repository, ignore rules for saves and logs; an empty test passes.
  - Verify: `python -m pytest -q`
- [x] **0.2 Build script**
  - Result: a probe mod appears in `mod/fu_probe`, with metadata and UTF-8 BOM.
  - Verify: `python tools/validate.py build fu_probe`
- [x] **0.3 🎮 Automatic launch and logging**
  - Result: Claude starts the game in debug mode with the probe mod and uses its console; an `FU|` line appears in `debug.log`. Done through the game's own launch options; the console was not needed and was not tested.
  - Verify: `python tools/probe.py log`
- [x] **0.4 🎮 Year 1 bookmark (Q1)**
  - Result: the game opens on 1.1.1; it is known whether `START_DATE` must change.
  - Verify: `python tools/probe.py date`
- [x] **0.5 🎮 Read a text save (Q8)**
  - Result: countries, owners and population are extracted.
  - Verify: `python tools/probe.py save`
- [x] **0.6 🎮 `culture_locked` and dormant faiths (Q3, Q4)**
  - Result: race stays put, faith changes, a dormant faith gains followers.
  - Verify: `python tools/probe.py faith`
- [x] **0.7 🎮 Variables on gods, both currencies (Q5, Q6)**
  - Result: yes or no for each, with a fallback chosen.
  - Verify: `python tools/probe.py storage`
- [x] **0.8 🎮 Shared culture, no vanilla content (Q9, Q10)**
  - Result: the game starts; effects on diplomacy are recorded.
  - Verify: `python tools/probe.py strip`
- [x] **0.9 `logcopy`**
  - Result: rotated log parts are copied with no lost lines.
  - Verify: `python -m pytest tests/test_logcopy.py -q`
- [x] **0.10 🎮 Timed 25-year run (Q7)**
  - Result: log fill rate, copy interval, projected full run time, and whether Claude can chain segments unattended.
  - Verify: `python tools/probe.py timing`
- [x] **0.11 🎮 Full run, years 1–1337 (Q2)**
  - Result: a timing for every 25 years. This is an estimate, because the 600-country world does not exist yet.
  - Verify: `python tools/probe.py timing --full`
- [x] **0.11a 🎮 Speed options** (added at the author's request)
  - Result: seconds per year from the same save and years for: default; `maximize_tick_speed` on; the debug tweak `RenderFramesIfNeeded` off (debug mode, console command `tweak`); both; process priority High against the current Below normal. The fastest one is used for later runs.
  - Verify: `python tools/probe.py speed`
- [x] **0.12 Record the answers**
  - Result: `tests/M0.md` answers all 10 questions; SPEC.md is corrected.
  - Verify: `python tools/validate.py m0`

## M1. God generator

- [x] **1.1 `aspects.yaml`**
  - Result: 114 aspects with names and descriptions in both languages, price and sphere; group and sphere counts match the spec.
  - Verify: `python tools/validate.py data aspects`
- [x] **1.2 Spheres, compatibility, lifestyles**
  - Result: a 14×14 table, manual pairs, 6 lifestyles.
  - Verify: `python tools/validate.py data spheres`
- [x] **1.3 Races and name generators**
  - Result: 12 races plus undead; spawn shares total 100%.
  - Verify: `python tools/validate.py data races`
- [x] **1.4 Gods**
  - Result: 14 gods within budget, at most 4 esoteric.
  - Verify: `python -m pytest tests/test_gods.py -q`
- [x] **1.5 Relations and pantheons**
  - Result: `R` within ±100; pantheons of 1–5 gods; no esoteric heads.
  - Verify: `python -m pytest tests/test_pantheons.py -q`
- [x] **1.6 Faiths**
  - Result: 16–24 active faiths, each with 2 successors and 1 heresy.
  - Verify: `python -m pytest tests/test_faiths.py -q`
- [x] **1.7 `worldgen` command and report**
  - Result: the same seed gives identical files.
  - Verify: `python tools/worldgen.py --seed 1 --check-repeat`
- [x] **1.8 Bulk check**
  - Result: 1000 seeds pass; every aspect appears at least once.
  - Verify: `python tools/validate.py seeds --count 1000`

## M2. Empty Earth

- [x] **2.1 Map data from the game files**
  - Result: terrain, climate and neighbours for each land location.
  - Verify: `python tools/validate.py map`
- [x] **2.2 Spawn points**
  - Result: about 600 on all continents, at least 5 per race, minimum spacing kept.
  - Verify: `python tools/validate.py spawns --seed 1`
- [x] **2.3 Export races, languages, faiths and gods**
  - Result: valid script files; all keys start with `fu_`.
  - Verify: `python tools/validate.py build fu_sim`
- [x] **2.4 Export countries, population and bookmark**
  - Result: every spawn has a country, capital and population.
  - Verify: `python tools/validate.py setup fu_sim`
- [x] **2.5 🎮 Remove vanilla content, one category at a time**
  - Result: the game starts after each removal, with no new `fu_` errors.
  - Verify: `python tools/validate.py errorlog`
- [x] **2.6 🎮 10-year run**
  - Result: reaches year 11 with no crash or `fu_` errors.
  - Verify: `python tools/validate.py run --until 11`

## M3. Simulation

World acceptance needs necromancers, gods and schisms, so their basic versions are built here (3.7–3.9) and completed in M5 and M6.

- [x] **3.1 Event log format**
  - Result: all 13 types parse; duplicates are removed.
  - Verify: `python -m pytest tests/test_log.py -q`
- [x] **3.2 Acceptance checker**
  - Result: every limit in SPEC 9.5 has passing and failing tests.
  - Verify: `python -m pytest tests/test_accept.py -q`
- [x] **3.3 🎮 Settlement**
  - Result: countries expand into empty neighbouring locations.
  - Verify: `python tools/validate.py events EXPAND`
- [x] **3.4 🎮 Technology pace**
  - Result: the projected 1337 level is near vanilla; later ages are locked.
  - Verify: `python tools/validate.py tech`
- [x] **3.5 🎮 Collapses and civil wars**
  - Result: large countries break up more often.
  - Verify: `python tools/validate.py events COLLAPSE CIVIL_WAR`
- [x] **3.6 🎮 Disasters**
  - Result: they occur without wiping out the world.
  - Verify: `python tools/validate.py events DISASTER`
- [x] **3.7 🎮 Simplified gods**
  - Result: pools, relations and miracles change over time.
  - Verify: `python tools/validate.py events GOD_REL MIRACLE`
- [x] **3.8 🎮 Schisms and heresies**
  - Result: dormant faiths activate; at least half stay in reserve.
  - Verify: `python tools/validate.py events SCHISM HERESY`
- [x] **3.9 🎮 Basic necromancers and vampires**
  - Result: 5 republics appear; the last 2 are protected.
  - Verify: `python tools/validate.py outcasts`
- [x] **3.10 🎮 100-year trial**
  - Result: no crash; trends are heading towards the 9.5 limits; speed is measured again on the real world.
  - Verify: `python tools/validate.py accept --trend`
- [ ] **3.11 🎮 Full run to 1337**
  - Result: the world passes acceptance.
  - Verify: `python tools/validate.py accept --seed 1`
  - **Postponed by the author on 25.12.2026; M3 is closed without it.** M4 can be built on a save of the 100-year trial, but its checks with `--seed 1` need this run. See the first rows of KNOWN_ISSUES.md.

## M4. Export

- [ ] **4.1 Save to world data**
  - Result: everything listed in SPEC 9.4 is extracted.
  - Verify: `python tools/export.py extract --seed 1 --check`
- [ ] **4.2 World data to `play` build**
  - Result: a complete 1337 setup folder; active wars become truces.
  - Verify: `python tools/validate.py setup fu_play`
- [ ] **4.3 Place names**
  - Result: every location is named in its main race's language.
  - Verify: `python tools/validate.py names --seed 1`
- [ ] **4.4 Chronicle**
  - Result: 100–200 world events and 3–7 per country, in both languages.
  - Verify: `python tools/validate.py chronicle --seed 1`
- [ ] **4.5 Repeatable export**
  - Result: two exports are identical.
  - Verify: `python tools/export.py build --seed 1 --check-repeat`
- [ ] **4.6 🎮 Start in 1337**
  - Result: owners, population and faiths match the simulation save.
  - Verify: `python tools/export.py compare --seed 1`

## M5. Gods in play

- [ ] **5.1 🎮 Full power pool**
  - Result: yearly income matches the formula in SPEC 5.1.
  - Verify: `python tools/validate.py pools`
- [ ] **5.2 🎮 Favour and patron**
  - Result: favour rises and falls; changing patron halves it.
  - Verify: `python tools/validate.py favour`
- [ ] **5.3 🎮 Miracle requests**
  - Result: highest favour goes first; refusals return 75%.
  - Verify: `python tools/validate.py requests`
- [ ] **5.4 🎮 Miracles for 14 spheres**
  - Result: minor, medium and great versions all work.
  - Verify: `python tools/validate.py miracles --spheres`
- [ ] **5.5 🎮 25 special aspects**
  - Result: each has its own working miracle.
  - Verify: `python tools/validate.py miracles --special`
- [ ] **5.6 🎮 Demands**
  - Result: one every 4–8 years, with 4 possible answers.
  - Verify: `python tools/validate.py demands`
- [ ] **5.7 🎮 AI**
  - Result: follows SPEC 5.5; at most one request a year.
  - Verify: `python tools/validate.py ai`
- [ ] **5.8 🎮 Full necromancers**
  - Result: conversion, purity, shield and both movements work.
  - Verify: `python tools/validate.py necromancers`
- [ ] **5.9 🎮 Full vampires**
  - Result: blood tax and outcast penalties work.
  - Verify: `python tools/validate.py vampires`
- [ ] **5.10 🎮 100-year observation**
  - Result: the AI asks for miracles, some requests are refused, and no pool stays empty or full.
  - Verify: `python tools/validate.py balance --years 100`

## M6. Schism and release

- [ ] **6.1 🎮 Omens and rupture**
  - Result: the crisis starts by the rules; reconciliation cancels it.
  - Verify: `python tools/validate.py crisis --phases 1-2`
- [ ] **6.2 🎮 War of faiths and outcome**
  - Result: all outcomes are reachable.
  - Verify: `python tools/validate.py crisis --phases 3-4`
- [ ] **6.3 Texts**
  - Result: no missing Russian or English keys.
  - Verify: `python tools/validate.py loc`
- [ ] **6.4 🎮 Performance**
  - Result: at most 25% slower than vanilla.
  - Verify: `python tools/validate.py perf`
- [ ] **6.5 🎮 Full game**
  - Result: runs from 1337 to the end date without a crash.
  - Verify: `python tools/validate.py run --until 1836`
- [ ] **6.6 🎮 Choose worlds**
  - Result: 1–3 worlds pass acceptance; the author makes the final choice.
  - Verify: `python tools/validate.py accept --all`
- [ ] **6.7 Release**
  - Result: the package is complete; it is published only after the author approves.
  - Verify: `python tools/validate.py release`
