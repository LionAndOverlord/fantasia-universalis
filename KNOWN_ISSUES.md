# Known issues

Problems found but not solved, and things not yet checked. When one is solved, move the lesson to [DEVELOPMENT_NOTES.md](DEVELOPMENT_NOTES.md) and delete the entry.

## To solve

| Issue | What was seen | Stage |
|---|---|---|
| Population grows without limit | 12 million in year 2, 98 million in 501, 1.18 billion in 1337. The vanilla 1337 setup has 393.8 million (`setup/1337/06_pops.txt`), so the limits of SPEC 9.5 (50–120%) are 197–473 million | M3 |
| Year 1 stands still | In the 10-year run nobody gained or lost a location. People of the 600 countries fell from 12.3 to 11.1 million, while the wild land grew from 0.14 to 0.51 million, so some may be moving there. Burghers and soldiers (4.5% of the people in the setup) are gone by year 2; perhaps there are no buildings to employ them | M3 (3.3) |
| One race takes over | Orcs had 58% of people at the start and 98% in 1337. The probe gave them the most countries, and nearly everyone followed the faith that does not block assimilation, so the real world needs its own check | M3 |
| Colonizing may still start late | The AI pays for colonial charters only from a tax base of 100 (`AI_COLONIZE_TAX_BASE_THRESHOLD`); the tags `SWE`, `POR` and `KUR` are exempt | M3 |
| Schisms start far from their condition | A pantheon is made of friends, so its worst pair starts at a mutual `R` of 13 to 44 (middle half of 1000 worlds). SPEC 8 needs −40 on one side, so the game has to spoil relations by 50 points or more | M3, M5 |
| A schism is prepared for one pair of gods only | Successor faiths and their leaders are fixed by the generator (`rift` in `world.yaml`). The condition in SPEC 8 says "two of them", but the crisis can only use that pair. About half of the pantheons (3.9 of 7.5) have a single possible leader and no pair | M6 |
| Esoteric gods among gods they dislike | A lone esoteric god is put into the best pantheon available, which may still be a bad one. In 1000 worlds 153 of 1306 have a mutual `R` below 0 with a companion, 15 of them −40 or lower. The schism condition of SPEC 8 can therefore be true at the start because of a god who may not lead a faith | M6 |
| Keys of different worlds would collide | Every world uses the same keys: `fu_god_01`, `fu_faith_01_a` and so on. If several worlds go into one mod, the seed has to be part of the key | M4 |
| Demand texts of the aspects are not written | SPEC 4.2 wants them for all 114. `data/aspects.yaml` has names and descriptions | M5, M6 |
| Countries of one race ally and survive more often | 66 alliances against 11; 176 countries left against 112. One run | M3 |
| Trolls live in places that do not suit them | Only about 60–70% of their countries stand on land from their list of preferences; other races do better. `python tools/spawns.py` prints the numbers | M3 |
| Necromancers are not placed | Year 1 has no undead, and the faith `fu_faith_apostate` sleeps (`dormant` in `data/outcasts.yaml`). Script has to wake it with the first necromancer | M3 (3.9) |
| Placeholder looks | Faiths have no icons of their own, countries get random flags, and the names of locations are still those of Earth | M4 |
| Modifiers of races and lifestyles are first guesses | `modifiers` in `data/races.yaml` and `data/lifestyles.yaml`. Only checked to exist in the game | M3 |
| Vanilla texts name what is gone | About 17,900 notices at each start (`language_names.cpp`) about names in removed languages, and one line for each unused vanilla modifier or religion icon. Harmless: they do not grow with the length of a run | M4 |

## Not explained

- One build of `fu_sim` crashed while loading, right after the messages of `building_type.cpp`. Conditions were half removed in it (empty `create_visible`, `has_special_status_in_international_organization = { }`), and `hre_buildings.txt` had lost its organisation. All three were corrected together and the crash did not return, so which one caused it is not known.
- The game crashed while loading when a year 1 bookmark used the vanilla folder `setup/1337`, with graphics. It happened once and was not repeated. Memory was also low at the time.
- With the flat modifier `global_pop_assimilation_speed = -10`, the orcs in a test group shrank from 10.4 to 3.0 thousand. We use the percentage modifier instead.
- After a `.gui` file is changed in a running game, its commands sometimes run again and sometimes do not.

## Not checked

- Whether countries outside Europe now colonize and explore. The new rules are in force in the save, but their effect needs decades. In the probe world, with the vanilla rules, 448 of 600 countries never grew beyond two locations. Look at this first in 3.3.
- Whether general vanilla content that stayed (disasters, laws, casus belli, advances) works well without the historical part. Only errors were looked at, not what countries do.
- What our faiths lack without the removed parts: they have no religious aspects, schools, focuses, figures or holy sites, and actions that need those are closed.
- Whether any path to a new race is left. The build has no `change_culture` and the three actions that changed a country's race are closed, but only a long run shows whether a country still changes.
- Whether the texts in `data/` read well. The checks only see that both languages are filled in; the Russian and English wording needs the author's eye. Generated names can still match an ordinary word by accident.
- Whether the same `-seed` gives the same world over 1336 years, or after continuing from a save. Only 13 months were compared.
- Whether `location_modifier` and `character_modifier` of a culture work. Only `country_modifier` was seen working.
- Whether the block on assimilation holds for longer than 25 years, and against other bonuses.
- Whether several worlds with their own bookmarks can be shipped in one mod.
- How large `debug.log` can grow before the game cuts it: more than 28.8 MB.
- The game's console, opened by hand. Launch options were enough.
- The run time of the real world. In the probe world most continents stood still because of the colonization rule, there were few wars and none of our scripts. 4.6 hours is therefore a lower estimate.
- Memory and speed of the "play" build with graphics on 16 GB of memory.
