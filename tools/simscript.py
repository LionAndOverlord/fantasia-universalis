"""Script of the history simulation that depends on the world or on data/simulation.yaml (SPEC 9.2).

The rules themselves are written by hand in mod_src/sim. This module adds the numbers, the gods with their relations,
the pairs that can split a pantheon, one miracle for each sphere, and the limits of technology.
"""
import re

import accept
import content
import mapdata
import vanilla
from paths import GAME_DIR
from worldfiles import block, join, loc_file, main_sphere, modifiers

RESEARCH_COST = 140             # the game has 25; decides when the advances of the start of 1337 are known
SPHERES = {                     # what a miracle gives to a country for ten years
    "growth": {"global_population_growth": 0.002, "global_monthly_food_modifier": 0.1},
    "death": {"global_disease_resistance": 0.1, "tolerance_own": 1},
    "elements": {"global_hostile_attrition": 1, "global_monthly_food_modifier": 0.05},
    "paths": {"army_movement_speed": 0.1, "global_merchant_power": 0.05},
    "order": {"global_max_control": 0.05, "tolerance_own": 1},
    "change": {"cultural_tradition_modifier": 0.1, "global_construction_speed": 0.05},
    "war": {"discipline": 0.05, "global_levy_size_modifier": 0.1},
    "concord": {"diplomatic_reputation": 1, "diplomatic_capacity_modifier": 0.1},
    "prosperity": {"global_max_rgo_size_modifier": 0.05, "global_merchant_power": 0.1},
    "knowledge": {"global_max_literacy": 5, "research_speed_modifier": 0.05},
    "secrecy": {"diplomatic_capacity_modifier": 0.1, "global_defensive": 0.1},
    "fate": {"army_light_infantry_power": 0.05, "global_life_expectancy": 5},
    "feelings": {"stability_cost_efficiency": 0.1, "tolerance_own": 1},
    "faith": {"tolerance_heathen": 1, "tolerance_heretic": 1},
}


def rates(quick):
    data = content.load("simulation")
    values = {**data["rates"], **(data["quick"] if quick else {})}
    return join(f"fu_{k} = {v}" for k, v in values.items())


def world_effects(world):
    gods, faiths = world["gods"], world["faiths"]
    number = {g["id"]: g["id"].removeprefix("god_") for g in gods}
    key = {g: f"god:fu_{g}" for g in number}
    asleep = [f for f in faiths if f["kind"] != "active"]
    active = [f for f in faiths if f["kind"] == "active"]
    child = {(f["parent"], f["id"][-1]): f["id"] for f in asleep}
    pantheons = {p["id"]: p for p in world["pantheons"]}

    def entry(name, god, value):
        return f"add_to_global_variable_map = {{ name = {name} key = {key[god]} value = {value} }}"

    start = [f"set_global_variable = {{ name = {k} value = {v} }}" for k, v in {
        "fu_countries": 600, "fu_awake": 0, "fu_awake_limit": len(asleep) // 2 - 1, "fu_republics": 0,
        "fu_republics_made": 0, "fu_owned": 600, "fu_land_total": len(mapdata.locations())}.items()]
    start += [f"religion:fu_{f} = {{ set_variable = {{ name = fu_id value = flag:{f} }} }}"
              for f in [f["id"] for f in faiths] + list(content.load("outcasts")["faiths"])]
    for g in gods:
        start += [f"add_to_global_variable_list = {{ name = fu_gods target = {key[g['id']]} }}",
                  entry("fu_power", g["id"], 50), entry("fu_income", g["id"], 0),
                  entry("fu_ids", g["id"], f"flag:{g['id']}"),            # a god cannot have variables
                  entry("fu_audience", g["id"], round(100 * g["audience"]))]
        if g["esoteric"]:
            start.append(f"add_to_global_variable_list = {{ name = fu_esoteric target = {key[g['id']]} }}")
        start += [entry(f"fu_opinion_{number[g['id']]}", other, value)
                  for other, value in world["relations"][g["id"]].items()]
    styles = content.load("lifestyles")["lifestyles"]
    for f in faiths:
        style = styles[f["lifestyle"]]
        if style["free"]:
            other = next(g for g in style["governments"] if g != "monarchy")
            start.append(f"religion:fu_{f['id']} = {{ set_variable = {{ name = fu_government value = government_type:{other} }} }}")
    for f in active:
        start.append(block(f"religion:fu_{f['id']}", *(
            f"set_variable = {{ name = fu_{name} value = religion:fu_{child[f['id'], end]} }}"
            for name, end in [("successor_a", "a"), ("successor_b", "b"), ("heresy", "h")])))

    opinion = [block("if", f"limit = {{ scope:fu_first = {key[g]} }}", block(
        "set_local_variable", "name = fu_new", block(
            "value", f'value = "global_variable_map(fu_opinion_{n}|scope:fu_second)"', "add = $amount$", "min = -100", "max = 100")),
        f"remove_from_global_variable_map = {{ name = fu_opinion_{n} key = scope:fu_second }}",
        f"add_to_global_variable_map = {{ name = fu_opinion_{n} key = scope:fu_second value = local_var:fu_new }}")
        for g, n in number.items()]

    miracle = [block("if", f"limit = {{ scope:fu_god = {key[g['id']]} }}",
                     f"add_country_modifier = {{ modifier = fu_miracle_{main_sphere(g)} years = 10 mode = replace size = $size$ }}",
                     "set_global_variable = { name = fu_who value = root }",
                     "set_global_variable = { name = fu_where value = root.capital }",
                     f'debug_log = "FU|[GetDateString]|MIRACLE|[GetGlobalVariable(\'fu_who\').GetCountry.GetTag]|{g["id"]}|'
                     f'[GetGlobalVariable(\'fu_where\').GetLocation.GetTag]| $tier$ {main_sphere(g)}"') for g in gods]

    torn, calm = [], []
    for f in active:
        rift, me = pantheons[f["pantheon"]].get("rift"), f"religion:fu_{f['id']}"
        ready = (f"{me} = {{ num_countries_in_religion >= 4 }} "
                 f"religion:fu_{child[f['id'], 'a']} = {{ is_religion_enabled = no }}")
        if rift:
            a, b = rift
            why = block("OR", *(f'"global_variable_map(fu_opinion_{number[x]}|{key[y]})" <= -40' for x, y in [(a, b), (b, a)]))
            torn.append(block("if", block("limit", why, ready), f"{me} = {{ add_to_list = fu_torn }}"))
            calm.append(block("if", f"limit = {{ scope:fu_old = {me} }}", *(
                f"{key[x]} = {{ save_scope_as = fu_first }}\n{key[y]} = {{ save_scope_as = fu_second }}\n"
                "fu_change_opinion = { amount = 40 }" for x, y in [(a, b), (b, a)])))
        else:                                   # one god alone: the faith splits over how to live (SPEC 3.3)
            why = f"world_religion_percentage = {{ religion = {me} value >= fu_crowded_faith }}"
            torn.append(block("if", block("limit", why, ready),
                              block("random", "chance = fu_crowded_chance", f"{me} = {{ add_to_list = fu_torn }}")))

    races = [block("if", block("limit", f"NOT = {{ has_global_variable = fu_no_{r} }}",
                               f"world_culture_population = {{ culture = culture:fu_{r} value < {accept.ALIVE:g} }}"),
                   f"set_global_variable = {{ name = fu_no_{r} value = yes }}",
                   f'debug_log = "FU|[GetDateString]|RACE_EXTINCT|{r}|||"')
             for r, d in content.load("races")["races"].items() if d["share"]]
    return join([block("fu_prepare_world", *start), block("fu_change_opinion", *opinion),
                 block("fu_grant_miracle", *miracle), block("fu_find_torn_faiths", *torn),
                 block("fu_calm_rivals", *calm), block("fu_count_races", *races)])


def open_advances(government=None):
    """What can be researched before 1337: what vanilla countries know at its start, and the way to it.

    With a government only what a country with it can learn.
    """
    data, needs = content.load("start_advances"), {}
    for f in sorted((GAME_DIR / "in_game/common/advances").glob("*.txt")):
        text = re.sub(r"#[^\n]*", "", f.read_text(encoding="utf-8-sig"))
        for m in re.finditer(r"^(\w+)\s*=\s*\{(.*?)^\}", text, re.M | re.S):
            needs[m[1]] = re.findall(r"^\s*requires\s*=\s*(\w+)", m[2], re.M)
    found, queue = set(), data["everyone"] + [
        a for g, names in data["by_government"].items() if government in (None, g) for a in names]
    while queue:
        a = queue.pop()
        if a not in found:
            found.add(a)
            queue += needs[a]
    return found


def advances():
    """Vanilla advances where only the open ones can be researched.

    The first age lasts until 1342, so later ages are closed by themselves; without this a country would also learn
    the advances of the first age that a vanilla country learns after 1337.
    """
    cleaned, out = vanilla.generate()["files"], {}
    known, opened = accept.advances(), open_advances()
    folder = "in_game/common/advances"
    for f in sorted((GAME_DIR / folder).glob("*.txt")):
        rel = f"{folder}/{f.name}"
        text = cleaned.get(rel, f.read_text(encoding="utf-8-sig")).replace("\r\n", "\n")

        def close(m):
            if known.get(m[1]) != "age_1_traditions" or m[1] in opened:
                return m[0]
            body, shut = re.subn(r"(\bpotential\s*=\s*\{)", r"\1 always = no", m[2], count=1)
            return f"{m[1]} = {{{body if shut else chr(10) + chr(9) + 'potential = { always = no }' + m[2]}"

        new = re.sub(r"^(\w+)[ \t]*=[ \t]*\{(.*?^\})", close, text, flags=re.M | re.S)
        if new != text:
            out[rel] = new
    return out


def generate_quick():
    return {"in_game/common/script_values/fu_rates.txt": rates(True)}


def generate(world):
    used = {main_sphere(g) for g in world["gods"]}
    names = {k: {lang: v[lang] for lang in content.LANGUAGES} for k, v in content.load("spheres")["spheres"].items() if k in used}
    texts = {"STATIC_MODIFIER_NAME_fu_crowding": {"en": "Crowded lands", "ru": "Тесные земли"},
             "STATIC_MODIFIER_NAME_fu_growth": {"en": "The young world", "ru": "Молодой мир"},
             "STATIC_MODIFIER_NAME_fu_hidden_shield": {"en": "Nobody knows where they went", "ru": "Никто не знает, куда они ушли"}}
    texts |= {f"STATIC_MODIFIER_NAME_fu_miracle_{k}": {"en": f"Miracle: {v['en']}", "ru": f"Чудо: {v['ru']}"}
              for k, v in names.items()}
    return {
        "in_game/common/script_values/fu_rates.txt": rates(False),
        "in_game/common/scripted_effects/fu_world.txt": world_effects(world),
        "main_menu/common/static_modifiers/fu_miracles.txt": join(
            block(f"fu_miracle_{k}", "game_data = { category = country }", *(f"{m} = {v}" for m, v in effects.items()))
            for k, effects in SPHERES.items() if k in used),
        **advances(), **loc_file("fu_sim", texts)}
