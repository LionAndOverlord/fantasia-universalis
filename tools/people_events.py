"""Peoples in the history and in play (PLAN 5.7b). Only the history has slot ids and a log."""
import content
import peoples
import vanilla
from worldfiles import block, join

ACTION = "in_game/common/generic_actions/culture.txt"
COUNTRY = "is_real_country = yes is_rebel_country = no num_locations > 0"
LIVING = "NOR = { has_culture_group = culture_group:fu_undead_group has_culture_group = culture_group:fu_vampire_group }"
ORDINARY = "NOR = { religion = religion:fu_faith_blood religion = religion:fu_faith_apostate }"
WHO = "[GetGlobalVariable('fu_who').GetVariable('fu_id').GetFlagName]"
WHOM = "[GetGlobalVariable('fu_whom').GetVariable('fu_id').GetFlagName]"
TAG = "[GetGlobalVariable('fu_who').GetCountry.GetTag]"


def roll(chance, *body):
    return block("random", f"chance = {chance}", *body)


def relations(data, history):
    """Views are directional. The other country gets its own turn. Never step beyond the two ends."""
    def step(amount, bound, word):
        return block("root.culture", block("if",
            f"limit = {{ cultural_view = {{ target = scope:fu_contact value {bound} }} }}",
            f"change_cultural_view = {{ target = scope:fu_contact change = {amount} }}",
            "set_global_variable = { name = fu_who value = root.culture }" if history else "",
            "set_global_variable = { name = fu_whom value = scope:fu_contact }" if history else "",
            f'debug_log = "FU|[GetDateString]|VIEW|{WHO}|{WHOM}||{word}"' if history else ""))

    better, worse = step(1, "< kindred", "up"), step(-1, "> enemy", "down")

    def meeting(up):
        return block("random_list", block(str(up), better), block(str(100 - up), worse))

    other = block("limit", COUNTRY, "NOT = { culture = root.culture }")
    remember = "culture = { save_scope_as = fu_contact }"
    return block("fu_people_contact",
        block("if", "limit = { at_war = yes }", roll(data["war"],
            block("random_country_at_war_with", other, remember, worse))),
        block("else", roll(data["peace"], block("random_neighbor_country", other, remember,
            block("if", "limit = { religion = root.religion }", meeting(data["shared_faith"])),
            block("else", meeting(data["other_faith"]))))))


def persecution(data, history):
    """No on-assimilation hook: sample where the primary people live alongside a hostile minority.
    Leave the actual conversion to the engine. Move real pops, never create refugees or settlers.
    """
    victim = block("limit", "pop_size > 0.2", ORDINARY,
        block("culture", LIVING, "NOT = { is_primary_or_accepted_in = root }",
              "NOT = { is_tolerated_in = root }", "reverse_cultural_view = { target = root.culture value < neutral }"))
    log = join(["set_global_variable = { name = fu_who value = root }",
                "set_global_variable = { name = fu_whom value = scope:fu_victim }",
                "set_global_variable = { name = fu_where value = scope:fu_district }",
                "set_global_variable = { name = fu_at_risk value = pop_size }",
                f'debug_log = "FU|[GetDateString]|PERSECUTION|{TAG}|{WHOM}|'
                '[GetGlobalVariable(\'fu_where\').GetLocation.GetTag]|[GetGlobalVariable(\'fu_at_risk\').GetValue]"'])
    refuge = block("root", block("random_neighbor_country",
        block("limit", COUNTRY, "has_primary_or_accepted_culture = scope:fu_victim"),
        "random_owned_location = { save_scope_as = fu_asylum }"))
    settlers = block("root", block("random_pop",
        block("limit", "pop_size > 0.2", "culture = root.culture", "NOT = { location = scope:fu_district }"),
        f"split_pop = {{ fraction = {data['settlers']} location = scope:fu_district }}"))
    return block("fu_persecute", block("if", block("limit", ORDINARY, block("culture", LIVING)),
        roll(data["chance"], block("random_owned_location",
            "limit = { any_pop = { culture = root.culture } local_cultural_unity < 1 }",
            "save_scope_as = fu_district", block("random_pop", victim,
                "culture = { save_scope_as = fu_victim }", log if history else "",
                "clear_saved_scope = fu_asylum", refuge,
                f"add_pop_size = {{ value = pop_size multiply = -{data['killed']} }}",
                block("if", "limit = { exists = scope:fu_asylum }",
                      f"split_pop = {{ fraction = {data['flee']} location = scope:fu_asylum }}"), settlers)))))


def primary(text, lead, history):
    """The GUI calls this exact action. Replace only its disabled block in the cleaned file; keep the price,
    cooldown, subject rules and AI shortlist of the game. Check the target again when acting."""
    [old] = [n for n in vanilla.parse(text) if n.key == "change_primary_culture"]
    def eligible(target):
        return join([f"NOT = {{ culture = {target} }}",
                     f"culture = {{ has_shared_culture_group = {target} }}",
                     f"culture_population_in_country = {{ culture = {target} value > 0 }}"])

    choose = block("select_trigger", "looking_for_a = culture", "source = actor", "source_flags = include_all",
        "target_flag = target", 'name = "change_primary_culture_select_culture"',
        'none_available_msg_key = "change_primary_culture_no_cultures"', "column = { data = name }",
        block("ai_interaction_source_list", "scope:actor.dominant_culture ?= { add_to_list = source }"),
        block("visible", block("scope:actor", eligible("root"))),
        "enabled = { can_change_primary_culture = { country = scope:actor culture = root } }")
    log = join(["set_global_variable = { name = fu_who value = scope:actor }",
                "set_global_variable = { name = fu_whom value = scope:target }",
                "set_global_variable = { name = fu_old_primary value = scope:fu_former }",
                f'debug_log = "FU|[GetDateString]|PRIMARY|{TAG}|{WHOM}||'
                "[GetGlobalVariable('fu_old_primary').GetVariable('fu_id').GetFlagName]\""])
    change = block("effect", block("scope:actor", block("if",
        block("limit", "exists = scope:target", eligible("scope:target")),
        "culture = { save_scope_as = fu_former }", "change_culture = scope:target",
        "add_accepted_culture = scope:fu_former", log if history else "")))
    ai = block("ai_will_do", block("if", block("limit", block("scope:actor", "at_war = no",
        '"culture_percentage_in_country(scope:target)" > '
        f'{{ value = "culture_percentage_in_country(scope:actor.culture)" add = {lead} }}')), "add = 1000"))
    action = block(old.key, "type = owncountry", "potential = { }",
        "allow = { scope:actor = { is_colonial_subject = no in_civil_war = no } }",
        "ai_tick = monthly", "ai_tick_frequency = 12", "automation_tick = monthly", "automation_tick_frequency = 1",
        "price = price:change_primary_culture", "cooldown = { type = convert_culture years = 10 }", choose, change, ai)
    return text[:old.start] + action + text[old.end:]


def generate(history=False):
    data = content.load("peoples")
    pulse = join(["yearly_country_pulse = { on_actions = { fu_people_year } }",
                  block("fu_people_year", block("trigger", COUNTRY),
                        block("effect", "fu_people_contact = yes", "fu_persecute = yes", "fu_mix_peoples = yes"))])
    effects = join([relations(data["relations"], history), persecution(data["persecution"], history),
                    peoples.assimilation(join([ORDINARY, block("culture", LIVING)]))])
    return {"in_game/common/on_action/fu_people_year.txt": pulse,
            "in_game/common/scripted_effects/fu_people_events.txt": effects,
            ACTION: primary(vanilla.generate()["files"][ACTION], data["primary_lead"], history)}
