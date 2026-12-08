"""Generate Kytai's government, reunification diplomacy and focus branches."""
import argparse
import re
from pathlib import Path

from kytai_focus_data import AFR_DEVELOPMENT, FOCUS_TEXT, UNITY_FACTORIES
from kytai_irakut_data import KYT
import lore_data as L


parser = argparse.ArgumentParser()
parser.add_argument("--mod", default=L.DEFAULT_MOD)
mod = Path(parser.parse_args().mod)
lore_tags = {lore: tag for tag, lore in L.load_mod(mod)["tag2lore"].items()}


def write(rel, text):
    path = mod / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


events = """add_namespace = ktits_kytai

country_event = {
	# AFR: Kytai's military junta begins as the documented central-government claimant.
	id = ktits_kytai.1
	title = ktits_kytai.1.t
	desc = ktits_kytai.1.d
	is_triggered_only = yes
	fire_only_once = yes
	option = { name = ktits_kytai.1.a }
}

country_event = {
	# X06: the communist opposition receives its own introductory event.
	id = ktits_kytai.2
	title = ktits_kytai.2.t
	desc = ktits_kytai.2.d
	is_triggered_only = yes
	fire_only_once = yes
	option = { name = ktits_kytai.2.a }
}
"""
on_actions = """on_actions = {
	on_startup = {
		effect = {
			if = {
				limit = { NOT = { has_global_flag = ktits_kytai_initialized } }
				set_global_flag = ktits_kytai_initialized
				# on_startup has no reliable country scope: address the two tags directly.
				AFR = {
					set_country_flag = ktits_kytai_central_government
					country_event = { id = ktits_kytai.1 }
				}
				X06 = { country_event = { id = ktits_kytai.2 } }
			}
		}
	}
"""

ru = [
    ("ktits_kytai.1.t", "Приказ из Бэйчжао"),
    ("ktits_kytai.1.d", "На столе Чжао Лун-Тая разложены карты бывших областей. Связь с одними генералами ещё работает, другие уже поставили на дорогах свои заставы. В Бэйчжао утверждают, что правительство по-прежнему одно, но вернуть его власть придётся переговорами или силой."),
    ("ktits_kytai.1.a", "Собрать командование"),
    ("ktits_kytai.2.t", "Советы после распада"),
    ("ktits_kytai.2.d", "Рабочие и крестьяне присылают делегатов в Чжаочэн. Они не признают хунту Бэйчжао своим правительством и спорят о будущем: бороться за общий Кытай или прежде всего защитить собственную республику."),
    ("ktits_kytai.2.a", "Открыть съезд"),
]

P = "ktits_kytai_"
CENTRAL = P + "central_government"
UNITED = P + "united"
STATES = sorted(sid for _, _, states in KYT.values() for sid in states)
assert len(STATES) == len(set(STATES)) == 58


def block(key, body):
    return f"{key} = {{\n" + "\n".join(f"\t{line}" for line in body.splitlines()) + "\n}\n"


def any_of(items):
    return block("OR", "\n".join(items))


def condition_effect(condition, effect, key="if"):
    return block(key, block("limit", condition) + effect)


def localize(key, title, description=None):
    ru.append((key, title))
    if description:
        ru.append((key + "_desc", description))


def completed(key):
    return f"has_completed_focus = {P}{key}"


def build_factory(key):
    return f"{P}build_{key} = yes"


def factory(key):
    return f"set_country_flag = {P}factory_{key}\n" + build_factory(key) + "\n"


PATHS = {
    "communism": ("communist", "workers", "socialist", "Кытайская Социалистическая Республика"),
    "democratic": ("democratic", "assembly", "treaty", "Шэцюй"),
    "theology": ("theology", "clergy", "covenant", "Поднебесная"),
    "fascism": ("fascist", "command", "order", "Кытайский фашистский совет"),
    "neutrality": ("neutral", "headquarters", "mandate", "Кытай"),
}
COUNTRY = P + "participant = yes"
OWNED = P + "owns_region_land = yes"
DIRECT = P + "owns_and_controls_region = yes"
VALID_CENTRE = P + "valid_centre = yes"
INDEPENDENT = "exists = yes\nis_subject = no"
PENDING = P + "pending"
RECOGNIZED = P + "recognized"
SUBJECTION = P + "subjection"
DIP_STANCE = "is_subject = no\nexists = yes\nhas_war = no"
CATEGORY = P + "unity_category"
UNLOCK = any_of(map(completed, ("land", "afr_proposals", "afr_opposition", "x06_councils")))
REGION_STATE = P + "region_state = yes"
INTEGRITY = f"has_country_flag = {UNITED}\n{DIRECT}"
BORDER_STATE = block("any_neighbor_state", f"{REGION_STATE}\nis_owned_by = ROOT\nis_controlled_by = ROOT")

triggers = block(P + "participant", any_of(f"tag = {tag}" for tag in KYT))
triggers += block(P + "alliance_entry_ok", any_of((
    "NOT = { original_tag = AFR }",
    f"has_country_flag = {UNITED}",
    block("AND", "threat > 0.50\n" + block("any_enemy_country", block(
        "NOR", "\n".join(f"original_tag = {tag}" for tag in KYT)))),
)))
triggers += block(P + "region_state", any_of(f"state = {sid}" for sid in STATES))
triggers += block(P + "owns_region_land", block("any_owned_state", REGION_STATE))
triggers += block(P + "owns_and_controls_region", "is_subject = no\n" + "".join(
    block(sid, "is_owned_by = PREV\nis_controlled_by = PREV") for sid in STATES))
triggers += block(P + "valid_centre", f"{COUNTRY}\n{INDEPENDENT}\n{OWNED}\nhas_country_flag = {CENTRAL}")
triggers += block(P + "diplomatic_candidate", f"{COUNTRY}\n{DIP_STANCE}\n{OWNED}")
triggers += block(P + "recognition_candidate", f"{VALID_CENTRE}\nhas_war = no")

COUNT = P + "state_count"
PERCENT = P + "percentage"
unity_checks = [block(sid, "is_controlled_by = OWNER\n"
                      + block("owner", any_of(("tag = ROOT", "is_subject_of = ROOT")))) for sid in STATES]
count_effect = f"set_variable = {{ {COUNT} = 0 }}\n"
for check in unity_checks:
    count_effect += condition_effect(check, f"add_to_variable = {{ {COUNT} = 1 }}")
count_effect += (f"set_variable = {{ {PERCENT} = {COUNT} }}\n"
                 f"multiply_variable = {{ {PERCENT} = 100 }}\n"
                 f"divide_variable = {{ {PERCENT} = {len(STATES)} }}\n")

names = ""
drop_names = ""
for ideology, (_, _, _, name) in PATHS.items():
    cosmetic = P + "centre_" + ideology
    names += condition_effect(f"has_government = {ideology}\nNOT = {{ has_cosmetic_tag = {cosmetic} }}",
                              f"set_cosmetic_tag = {cosmetic}")
    drop_names += condition_effect(f"has_cosmetic_tag = {cosmetic}", "drop_cosmetic_tag = yes")
    localize(cosmetic, name)
    localize(cosmetic + "_DEF", name)
    for tag in KYT:
        localize(f"{cosmetic}_{tag}_ADJ", KYT[tag][0])

maintain_centre = condition_effect(VALID_CENTRE, names)
maintain_centre += block("else", f"clr_country_flag = {CENTRAL}\n" + drop_names)
relations = ""
for tag in KYT:
    relations += condition_effect(f"is_subject_of = {tag}",
        condition_effect(f"NOT = {{ has_country_flag = {SUBJECTION}_{tag} }}",
                         f"set_country_flag = {SUBJECTION}_{tag}"))
    relations += block("else", f"clr_country_flag = {SUBJECTION}_{tag}\n"
                               f"clr_country_flag = {RECOGNIZED}_{tag}")
effects = block(P + "count_unity", count_effect)
effects += block(P + "maintain_centre", maintain_centre)
effects += block(P + "track_subjects", relations)
effects += block(P + "tick", f"{P}maintain_centre = yes\n{P}track_subjects = yes\n"
    + condition_effect("exists = yes", f"{P}count_unity = yes\n"
                     + "\n".join(build_factory(key) for key in UNITY_FACTORIES)))

on_actions += block("on_daily", block("effect",
    condition_effect(COUNTRY, f"{P}tick = yes\n{P}campaign_tick = yes\n{P}update_union_morale = yes")))
on_actions += block("on_annex", block("effect", "".join(
    block(tag, condition_effect("exists = no", f"{P}tick = yes")) for tag in KYT)))

AI_PATHS = {
    "AFR": (
        ("CONGRESS", "afr_congress", 120, "Кытай под управлением ИИ выбирает переговоры с генералами областей."),
        ("CAMPAIGN", "afr_campaign", 80, "Кытай под управлением ИИ выбирает военную кампанию объединения."),
    ),
    "X06": (
        ("COMMON_REPUBLIC", "x06_republic", 120, "Республика Гунчань Чжуи под управлением ИИ стремится объединить области."),
        ("INDEPENDENT_REPUBLIC", "x06_independent", 80, "Республика Гунчань Чжуи под управлением ИИ укрепляет самостоятельность."),
    ),
}
AI_PATH_BY_FOCUS = {
    focus_key: (tag.lower(), option, weight)
    for tag, options in AI_PATHS.items()
    for option, focus_key, weight, _ in options
}
HISTORICAL = "is_historical_focus_on = yes"
HISTORICAL_PATH = {"afr": "CONGRESS", "x06": "COMMON_REPUBLIC"}


def focus_ai(key):
    if key not in AI_PATH_BY_FOCUS:
        priority = {
            "afr_staff": 1000, "x06_opposition": 1000,
            "afr_order": 220, "x06_congress": 220,
            "land": 150, "delegates": 120,
            "afr_loyal_delegates": 100, "afr_loyal_protocol": 100, "x06_councils": 100,
        }
        return f"factor = {priority.get(key, 6)}"
    tag, option, weight = AI_PATH_BY_FOCUS[key]
    chosen = f"has_game_rule = {{ rule = ktits_{tag}_paths option = {option} }}"
    default = f"has_game_rule = {{ rule = ktits_{tag}_paths option = DEFAULT }}"
    historical_weight = "add = 1000" if option == HISTORICAL_PATH[tag] else "factor = 0"
    return (f"factor = {weight}\n"
            + block("modifier", f"factor = 0\nNOR = {{ {chosen} {default} }}")
            + block("modifier", f"add = 1000\n{chosen}")
            + block("modifier", f"{historical_weight}\n{default}\n{HISTORICAL}"))


def write_ai_rules():
    rules = ""
    for tag, options in AI_PATHS.items():
        rule = f"ktits_{tag.lower()}_paths"
        label = f"KTITS_RULE_{tag}_PATHS"
        option_label = f"KTITS_RULE_OPT_{tag}_PATHS_"
        localize(label, f"Путь страны «{KYT[tag][0]}»")
        localize(label + "_DESC", "Путь страны под управлением ИИ.")
        localize(option_label + "DEFAULT", "ИИ выбирает по весам")
        localize(option_label + "DEFAULT_DESC", "ИИ выбирает один из доступных путей по игровым весам.")
        body = f'name = "{label}"\ngroup = "RULE_GROUP_AI_BEHAVIOR"\n'
        body += block("default", f'name = DEFAULT\ntext = "{option_label}DEFAULT"\ndesc = "{option_label}DEFAULT_DESC"')
        for option, key, _, description in options:
            title = FOCUS_TEXT[key][0]
            loc_key = option_label + option
            localize(loc_key, title)
            localize(loc_key + "_DESC", description)
            body += block("option", f'name = {option}\ntext = "{loc_key}"\ndesc = "{loc_key}_DESC"\nallow_achievements = no')
        rules += block(rule, body)
    write("common/game_rules/ktits_kytai_paths_rules.txt", rules)


def focus(key, x, y, parent, reward, *, prerequisite="", exclusive=(), branch="", once=False):
    fid = P + key
    if key in AFR_DEVELOPMENT:
        days, title, description = AFR_DEVELOPMENT[key]
    else:
        title, days, description = FOCUS_TEXT[key]
    localize(fid, title, description)
    body = (f"id = {fid}\nicon = GFX_goal_generic_major_war\n"
            f"x = {x}\ny = {y}\ncost = {days // 7}\n")
    if parent:
        body += block("prerequisite", f"focus = {P}{parent}")
    if exclusive:
        body += block("mutually_exclusive", "\n".join(f"focus = {P}{other}" for other in exclusive))
    if branch:
        body += block("allow_branch", branch)
    if prerequisite:
        body += block("available", prerequisite)
        body += "cancel_if_invalid = yes\n"
    if once:
        flag = fid + "_reward"
        reward = condition_effect(f"NOT = {{ has_country_flag = {flag} }}",
                                  f"set_country_flag = {flag}\n" + reward)
    return block("focus", body + block("ai_will_do", focus_ai(key)) + block("completion_reward", reward))


def pp(amount):
    return f"add_political_power = {amount}"


def stab(amount=0.03):
    return f"add_stability = {amount}"


def war_support(amount):
    return f"add_war_support = {amount}"


def experience(kind="army"):
    return f"{kind}_experience = 25"


political_gates = []
political_roots = [route[0] for route in PATHS.values()]
LOCAL_GENERAL = "NOT = { original_tag = AFR }"
focuses = focus("land", 140, 0, None, pp(25), branch=COUNTRY)
focuses += focus("delegates", 140, 1, "land", stab())
for x, (ideology, (entry, middle, end, _)) in zip(range(132, 149, 4), PATHS.items()):
    government = f"has_government = {ideology}"
    general_gate = LOCAL_GENERAL if ideology == "neutrality" else ""
    if general_gate:
        government += "\n" + general_gate
    political_gates.append((entry, government))
    focuses += focus(entry, x, 2, "delegates", pp(25), prerequisite=government,
                     exclusive=tuple(other for other in political_roots if other != entry),
                     branch=general_gate, once=True)
    if ideology == "neutrality":
        continue
    focuses += focus(middle, x, 3, entry, war_support(0.03) if ideology == "fascism" else stab(),
                     prerequisite=government, once=True)
    focuses += focus(end, x, 4, middle, pp(50), prerequisite=government, once=True)

NEUTRAL = "has_government = neutrality"
CENTRE_CANDIDATES = block("any_other_country", f"{P}recognition_candidate = yes")
RECOGNIZED_CENTRE = any_of(
    f"AND = {{ is_subject_of = {tag} has_country_flag = {RECOGNIZED}_{tag} }}" for tag in KYT)
recognition_access = any_of((block("AND", f"{DIP_STANCE}\n{CENTRE_CANDIDATES}"), RECOGNIZED_CENTRE))
focuses += focus("recognize", 147, 3, "neutral", pp(25),
                 prerequisite=f"{NEUTRAL}\n{recognition_access}",
                 exclusive=("independent",), once=True)
focuses += focus("agreement", 147, 4, "recognize", stab(), prerequisite=NEUTRAL, once=True)
focuses += focus("obligations", 147, 5, "agreement", factory("obligations"),
                 prerequisite=f"{NEUTRAL}\n{RECOGNIZED_CENTRE}", once=True)
focuses += focus("independent", 149, 3, "neutral", pp(25), exclusive=("recognize",),
                 prerequisite=f"{NEUTRAL}\n{INDEPENDENT}", once=True)
focuses += focus("headquarters", 149, 4, "independent", experience(), prerequisite=NEUTRAL, once=True)
focuses += focus("mandate", 149, 5, "headquarters", pp(50),
                 prerequisite=f"{NEUTRAL}\n{INDEPENDENT}", once=True)

UNION_MORALE = P + "union_morale"
UNION_UNFINISHED = f"NOT = {{ has_country_flag = {UNITED} }}"
union_morale_reward = condition_effect(UNION_UNFINISHED, f"add_ideas = {UNION_MORALE}")

focuses += focus("afr_staff", 157, 0, None, experience(), prerequisite=INDEPENDENT, branch="tag = AFR")
focuses += focus("afr_order", 157, 1, "afr_staff",
                 pp(50) + "\n" + condition_effect(VALID_CENTRE, f"{P}maintain_centre = yes"),
                 prerequisite=INDEPENDENT)
focuses += focus("afr_congress", 155, 2, "afr_order", stab() + "\n" + union_morale_reward,
                 exclusive=("afr_campaign",))
focuses += focus("afr_proposals", 155, 3, "afr_congress", pp(50))
focuses += focus("afr_joint", 155, 4, "afr_proposals", experience())
loyal_centre = f"tag = AFR\n{VALID_CENTRE}"
focuses += focus("afr_loyal_delegates", 151, 3, "afr_congress", pp(35), prerequisite=loyal_centre)
focuses += focus("afr_loyal_protocol", 151, 4, "afr_loyal_delegates", stab(), prerequisite=loyal_centre)
focuses += focus("afr_campaign", 159, 2, "afr_order", war_support(0.05) + "\n" + union_morale_reward,
                 exclusive=("afr_congress",))
focuses += focus("afr_opposition", 159, 3, "afr_campaign", experience())
focuses += focus("afr_army", 159, 4, "afr_opposition", factory("afr_army"))

X06_COURSE = INDEPENDENT + "\nhas_government = communism"
focuses += focus("x06_opposition", 166, 0, None, pp(25), prerequisite=X06_COURSE, branch="tag = X06")
focuses += focus("x06_congress", 166, 1, "x06_opposition", stab(), prerequisite=X06_COURSE)
focuses += focus("x06_republic", 164, 2, "x06_congress", pp(25) + "\n" + union_morale_reward, prerequisite=X06_COURSE,
                 exclusive=("x06_independent",))
focuses += focus("x06_councils", 164, 3, "x06_republic", pp(50), prerequisite=X06_COURSE)
focuses += focus("x06_program", 164, 4, "x06_councils",
                 factory("x06_program") + war_support(0.03), prerequisite=X06_COURSE)
focuses += focus("x06_independent", 168, 2, "x06_congress", stab(0.05),
                 prerequisite=X06_COURSE, exclusive=("x06_republic",))
focuses += focus("x06_defence", 168, 3, "x06_independent", experience(), prerequisite=X06_COURSE)
focuses += focus("x06_own", 168, 4, "x06_defence", factory("x06_own"), prerequisite=X06_COURSE)

localize(UNION_MORALE, "Войска объединения",
         "В донесениях с передовой рядом с приказами штаба всё чаще встречаются названия родных городов и деревень.")
union_morale_idea = block(UNION_MORALE,
    "picture = generic_neutrality_drift_bonus\nallowed = { always = no }\nremoval_cost = -1\n"
    + block("modifier", "army_core_attack_factor = 0.15"))
write("common/ideas/ktits_kytai_union_morale.txt", block("ideas", block("country", union_morale_idea)))

# Keep campaigns already in progress compatible with the new focus reward.
union_morale_paths = any_of((
    block("AND", "tag = AFR\n" + any_of((completed("afr_congress"), completed("afr_campaign")))),
    block("AND", "tag = X06\n" + completed("x06_republic")),
))
union_morale_update = condition_effect(
    f"{UNION_UNFINISHED}\nNOT = {{ has_idea = {UNION_MORALE} }}\n{union_morale_paths}",
    f"add_ideas = {UNION_MORALE}")
effects += block(P + "update_union_morale", union_morale_update)


def rival(other):
    restrictions = ("is_in_faction_with", "has_war_with", "has_truce_with",
                    "has_non_aggression_pact_with", "has_wargoal_against")
    return INDEPENDENT + "\n" + block("NOR", "\n".join(f"{key} = {other}" for key in restrictions))


def controlled_state(country, condition):
    return block("any_owned_state", f"is_controlled_by = {country}\n{condition}")


def border_target(tag):
    return rival("ROOT") + controlled_state(tag, BORDER_STATE)


def wargoal(kind, target):
    return block("create_wargoal", f"type = {kind}\ntarget = {target}")


MAGNOLIA = (lore_tags["MGN"], "X10")
BORDER_TARGET = any_of(block(tag, border_target(tag)) for tag in MAGNOLIA)
BORDER_EFFECT = "".join(condition_effect(block(tag, border_target(tag)), wargoal(P + "border_goal", tag))
                        for tag in MAGNOLIA)
BLACK = lore_tags["BLK"]
BLACK_TARGET = block(BLACK, rival("ROOT"))
focuses += focus("external_border", 175, 0, None, pp(50), branch=COUNTRY, prerequisite=INTEGRITY)
focuses += focus("external_hangar", 173, 1, "external_border", experience(), prerequisite=INTEGRITY)
focuses += focus("external_demands", 173, 2, "external_hangar", BORDER_EFFECT,
                 prerequisite=INTEGRITY + "\n" + BORDER_TARGET)
focuses += focus("external_ocean", 177, 1, "external_border", experience("navy"), prerequisite=INTEGRITY)
focuses += focus("external_navy", 177, 2, "external_ocean", wargoal("puppet_wargoal_focus", BLACK),
                 prerequisite=INTEGRITY + "\n" + BLACK_TARGET)

afr_ideas = ""


def institution(key, title, description, modifiers):
    global afr_ideas
    idea = P + "afr_" + key
    localize(idea, title, description)
    afr_ideas += block(idea, "picture = generic_neutrality_drift_bonus\nallowed = { always = no }\n"
                            "removal_cost = -1\n" + block("modifier", modifiers))
    return idea


charter = institution("territorial_charter", "Хартия областей",
                      "Договор позволяет областям восстанавливать свои учреждения за счёт общих средств.",
                      "stability_factor = 0.05\npolitical_power_factor = 0.05")
civil_service = institution("united_civil_service", "Гражданская служба Кытая",
                           "Служащие областей поступают на государственную службу по единому порядку.",
                           "stability_factor = 0.07\npolitical_power_factor = 0.10")
commands = institution("district_command", "Военные округа",
                      "Военные штабы обеспечивают новое правительство кадрами и связью между областями.",
                      "war_support_factor = 0.05\nsupply_consumption_factor = -0.05")
chief_staff = institution("united_staff", "Постоянный генеральный штаб",
                         "Интенданты и офицерские школы работают по единым планам для всех округов.",
                         "war_support_factor = 0.07\nsupply_consumption_factor = -0.08")
authority_crisis = institution("authority_crisis", "Кризис центральной власти",
                               "После потери областей совету приходится заново доказывать, что Бэйчжао может исполнить данные обещания.",
                               "stability_factor = -0.05\npolitical_power_factor = -0.10")
write("common/ideas/ktits_kytai_afr.txt", block("ideas", block("country", afr_ideas)))
weekly_authority = condition_effect("tag = AFR\n" + f"has_country_flag = {UNITED}",
    condition_effect(DIRECT + f"\nhas_idea = {authority_crisis}", f"remove_ideas = {authority_crisis}") +
    condition_effect(f"has_war = no\nNOR = {{ {DIRECT} has_idea = {authority_crisis} }}",
                     f"add_ideas = {authority_crisis}", key="else_if"))


def afr_factory(kind):
    return block("capital_scope", condition_effect("is_owned_by = ROOT\nis_controlled_by = ROOT",
        "add_extra_state_shared_building_slots = 1\n"
        + block("add_building_construction", f"type = {kind}\nlevel = 1\ninstant_build = yes")))


def afr_development(key, x, y, parent, reward, condition=""):
    return focus(key, x, y, parent, reward, branch="tag = AFR",
                 prerequisite=INTEGRITY + "\n" + condition, once=True)


def target_gate(tag, extra=""):
    return f"NOT = {{ has_wargoal_against = {tag} }}\n" + block(tag, rival("ROOT") + extra)


soviet = lore_tags["SVS"]
saraykum = lore_tags["SRK"]
musi, islands = lore_tags["MUS"], lore_tags["TRV"]
western_targets = {tag: target_gate(tag, controlled_state(tag, BORDER_STATE)) for tag in MAGNOLIA}
western_gate = any_of(block("AND", gate) for gate in western_targets.values())
western_rewards = "".join(condition_effect(gate, wargoal("puppet_wargoal_focus", tag))
                           for tag, gate in western_targets.items())
steppe_gate = target_gate(saraykum, any_of(("is_neighbor_of = ROOT",
                                         block("any_neighbor_country", "is_subject_of = ROOT"))))
coast = controlled_state("ROOT", "is_coastal = yes")

for data in (
    ("afr_charter", 153, 5, "afr_joint", f"add_ideas = {charter}"),
    ("afr_councils", 153, 6, "afr_charter", pp(50)),
    ("afr_budget", 153, 7, "afr_councils", afr_factory("industrial_complex")),
    ("afr_civil_service", 153, 8, "afr_budget", f"remove_ideas = {charter}\nadd_ideas = {civil_service}"),
    ("afr_commands", 159, 5, "afr_army", f"add_ideas = {commands}"),
    ("afr_demobilize", 159, 6, "afr_commands", stab(0.05)),
    ("afr_supply_directorate", 159, 7, "afr_demobilize", afr_factory("arms_factory")),
    ("afr_permanent_staff", 159, 8, "afr_supply_directorate",
     f"remove_ideas = {commands}\nadd_ideas = {chief_staff}"),
    ("afr_postwar_program", 163, 5, "afr_order", pp(50), any_of((completed("afr_charter"), completed("afr_commands")))),
    ("afr_industrial_corridors", 163, 6, "afr_postwar_program",
     block("add_tech_bonus", f"name = {P}afr_industry\nbonus = 0.5\nuses = 1\ncategory = industry")),
    ("afr_river_logistics", 163, 7, "afr_industrial_corridors",
     block("add_equipment_to_stockpile", "type = train_equipment_1\namount = 15\nproducer = ROOT")),
    ("afr_air_schools", 163, 8, "afr_river_logistics", experience("air")),
    ("afr_outer_policy", 174, 4, "external_border", pp(50)),
    ("afr_north_surveys", 170, 5, "afr_outer_policy", experience()),
    ("afr_north_claims", 170, 6, "afr_north_surveys", wargoal(P + "border_goal", soviet),
     target_gate(soviet, controlled_state(soviet, BORDER_STATE))),
    ("afr_west_staff", 174, 5, "afr_outer_policy", experience()),
    ("afr_west_demands", 174, 6, "afr_west_staff", western_rewards, western_gate),
    ("afr_steppe_demands", 174, 7, "afr_west_demands", wargoal("puppet_wargoal_focus", saraykum), steppe_gate),
    ("afr_ocean_staff", 178, 5, "afr_outer_policy", experience("navy"), coast),
    ("afr_musi_demands", 178, 6, "afr_ocean_staff", wargoal("puppet_wargoal_focus", musi), coast + target_gate(musi)),
    ("afr_island_demands", 178, 7, "afr_musi_demands", wargoal("puppet_wargoal_focus", islands), coast + target_gate(islands)),
):
    focuses += afr_development(*data)

begin, end = "# KTITS_KYTAI_UNITY_BEGIN", "# KTITS_KYTAI_UNITY_END"
generic = mod / "common/national_focus/generic.txt"
tree = generic.read_text(encoding="utf-8-sig")
tree = re.sub(r"\s*" + re.escape(begin) + r".*?" + re.escape(end), "", tree, flags=re.S)
last_brace = tree.rindex("}")
tree = tree[:last_brace].rstrip() + f"\n\n{begin}\n{focuses}{end}\n" + tree[last_brace:]
generic.write_text(tree, encoding="utf-8-sig", newline="\n")

localize(CATEGORY, "Объединение Кытая",
         f"Под властью правительства §Y[?{COUNT}|0]§! из 58 штатов области (§Y[?{PERCENT}|0]%§!).")
write("common/decisions/categories/ktits_kytai_unity.txt", block(CATEGORY,
      "icon = generic_propaganda\n" + block("visible", COUNTRY + "\n" + UNLOCK)))


def decision(key, title, description, cost, available, reward, ai, target=None, visible=None):
    fid = P + key
    localize(fid, title, description)
    body = f"icon = generic_propaganda\ncost = {cost}\nfire_only_once = no\n"
    if visible:
        body += block("visible", visible)
    if target:
        body += block("target_trigger", block("FROM", f"NOT = {{ tag = ROOT }}\n{target}"))
    body += block("available", available)
    body += block("ai_will_do", ai)
    body += block("complete_effect", reward)
    return block(fid, body)


centre_path = any_of(block("AND", f"has_government = {ideology}\n{completed(end)}")
                     for ideology, (_, _, end, _) in PATHS.items())
decisions = decision("declare_centre", "Объявить себя центральным правительством",
    "Представители областей вручают правительству право говорить от имени Кытая.",
    0, f"{INDEPENDENT}\n{OWNED}\n{block('count_triggers', 'amount = 29\n' + ''.join(unity_checks))}",
    f"set_country_flag = {CENTRAL}\n{P}maintain_centre = yes", "factor = 50",
    visible=f"NOT = {{ has_country_flag = {CENTRAL} }}\n{centre_path}")

resettable = [key for key, _ in political_gates] + ["recognize", "independent"]
reset_effect = "".join(condition_effect(completed(key), block("uncomplete_national_focus",
                       f"focus = {P}{key}\nuncomplete_children = yes\nrefund_political_power = no"))
                       for key in resettable)
decision_reset = any_of(block("AND", completed(key) + f"\nNOT = {{ {government} }}")
                       for key, government in political_gates)
decisions += decision("revise_course", "Пересмотреть курс",
    "После смены власти делегаты собираются вновь и решают, какой курс предложить областям.",
    50, any_of(gate for _, gate in political_gates), reset_effect, "factor = 20",
    visible=decision_reset)

COOLDOWN = P + "refused"
PAIR_FREE = f"NOR = {{ has_country_flag = {PENDING}_@ROOT has_country_flag = {COOLDOWN}_@ROOT }}"


def send_proposal(number):
    return block("FROM", f"set_country_flag = {{ flag = {PENDING}_@ROOT value = {number} days = 30 }}\n"
                         f"country_event = {{ id = ktits_kytai.{number} }}")


DIPLOMATIC = P + "diplomatic_candidate = yes"
RECOGNITION = P + "recognition_candidate = yes"
INTEGRATION = f"{COUNTRY}\nexists = yes\nhas_war = no\nis_subject_of = ROOT"
HISTORICAL_UNIFIER = P + "historical_unifier = yes"
triggers += block(P + "historical_unifier", f"{HISTORICAL}\nis_ai = yes\nis_subject = no\n" + any_of((
    f"AND = {{ tag = AFR OR = {{ {completed('afr_congress')} {completed('afr_campaign')} }} }}",
    f"AND = {{ tag = X06 {completed('x06_republic')} }}",
)))
LOYAL_GENERAL = f"{DIPLOMATIC}\n{NEUTRAL}\n{LOCAL_GENERAL}\n{completed('agreement')}"
LOYAL_OFFER = f"{loyal_centre}\nhas_war = no\n{completed('afr_loyal_protocol')}"


def has_union_goal(target):
    return f"has_wargoal_against = {{ target = {target} type = {P}union_goal }}"


decisions += decision("offer_union", "Предложить объединение",
    "Посланники несут соседнему правительству договор о совместном будущем и просят ответа до того, как замолчат переговоры.",
    50, DIP_STANCE, send_proposal(3),
    "factor = 3 modifier = { factor = 0 NOT = { strength_ratio = { tag = FROM ratio > 1.2 } } }\n"
    + block("modifier", f"factor = 8\n{HISTORICAL_UNIFIER}"),
    target=f"{DIPLOMATIC}\n{PAIR_FREE}")
decisions += decision("offer_submission", "Предложить подчинение",
    "Посланники отправляются в соседнюю столицу с условиями, на которых генерал готов признать её власть.",
    0, f"{DIP_STANCE}\n{NEUTRAL}", send_proposal(4), "factor = 8",
    target=f"{RECOGNITION}\n{PAIR_FREE}", visible=completed("agreement"))
decisions += decision("invite_loyal_general", "Предложить генералу подчиниться центру",
    "Бэйчжао отправляет договор генералу, который объявил, что готов признать центральную власть.",
    25, LOYAL_OFFER, send_proposal(6), "factor = 35",
    target=f"{LOYAL_GENERAL}\n{PAIR_FREE}", visible=f"tag = AFR\n{completed('afr_loyal_protocol')}")
integration_wait = any_of(
    f"AND = {{ ROOT = {{ tag = {tag} }} has_country_flag = {{ flag = {SUBJECTION}_{tag} days > 179 }} }}"
    for tag in KYT)
decisions += decision("offer_integration", "Переговоры с подконтрольной областью",
    "Представители зависимой области обсуждают с центром условия полного объединения.",
    50, DIP_STANCE, send_proposal(5), "factor = 8\n" + block("modifier", f"factor = 8\n{HISTORICAL_UNIFIER}"),
    target=f"{INTEGRATION}\n{integration_wait}\n{PAIR_FREE}")

def same_campaign_faction(other):
    return block("AND", f"is_in_faction = yes\nis_in_faction_with = {other}")


CAMPAIGN_COOLDOWN = P + "historical_campaign_cooldown"
WAR_STATE = f"{REGION_STATE}\nis_core_of = PREV\nis_owned_by = PREV\nis_controlled_by = PREV"
OPENING_BORDERS = {
    ("AFR", "X05"): ((243, 253), (243, 330), (243, 339), (440, 253)),
    ("AFR", "X08"): ((440, 452),),
    ("X06", "X02"): ((312, 421),),
    ("X06", "X08"): ((312, 307),),
}
for attacker in ("AFR", "X06"):
    treaties = block("NOR", f"has_truce_with = {attacker}\nhas_non_aggression_pact_with = {attacker}")
    campaign_target = (f"{INDEPENDENT}\nhas_war = no\n" + block("NOT", same_campaign_faction(attacker))
                       + any_of(("date > 1937.9.1", treaties)))
    triggers += block(P + "campaign_target_" + attacker.lower(), campaign_target)


def campaign_border(attacker, target):
    borders = [block(target, f"is_neighbor_of = {attacker}\n" + block("any_owned_state", REGION_STATE))]
    for own_state, target_state in OPENING_BORDERS.get((attacker, target), ()):
        borders.append(block("AND", block(str(own_state), f"is_owned_by = {attacker}")
                             + block(str(target_state), f"is_owned_by = {target}")))
    return any_of(borders) if len(borders) > 1 else borders[0]


def campaign_log(tag, message):
    return ('if = { limit = { has_global_flag = ktits_debug } '
            f'log = "KTITS:WAR:{tag}:{message}" }}\n')


def historical_declaration(attacker, target):
    end_truce = condition_effect(f"has_truce_with = {target}",
        campaign_log(attacker, f"UNION_TRUCE_ENDED target={target}")
        + block("set_truce", f"target = {target}\ndays = 0"))
    end_pact = condition_effect(f"has_non_aggression_pact_with = {target}",
        campaign_log(attacker, f"UNION_PACT_ENDED target={target}")
        + block("diplomatic_relation", f"country = {target}\nrelation = non_aggression_pact\nactive = no")
        + block(target, block("diplomatic_relation", f"country = {attacker}\nrelation = non_aggression_pact\nactive = no")))
    declare = block("declare_war_on", f"target = {target}\ntype = {P}union_goal")
    success = condition_effect(f"has_war_with = {target}",
        f"set_country_flag = {{ flag = {CAMPAIGN_COOLDOWN} value = 1 days = 120 }}\n")
    return (block("if", block("limit", "date > 1937.9.1") + end_truce + end_pact)
            + campaign_log(attacker, f"UNION_CAMPAIGN target={target}") + declare + success)


def historical_campaign(tag, rival_tag, early_focuses, extra=""):
    timing = "date > 1937.1.1\n" + any_of((
        "is_historical_focus_on = no", "date > 1937.9.1",
        *(completed(key) for key in early_focuses),
    ))
    target_check = f"{P}campaign_target_{tag.lower()} = yes"
    candidates = (rival_tag, *(other for other in KYT if other not in {tag, rival_tag}))
    declarations = []
    for candidate in candidates:
        eligibility = block(candidate, target_check) + campaign_border(tag, candidate)
        effect = condition_effect(eligibility, historical_declaration(tag, candidate))
        declarations.append(effect if not declarations else effect.replace("if =", "else_if =", 1))
    marker = P + "campaign_no_target_logged"
    diagnostics = ""
    for attacker, target in OPENING_BORDERS:
        if attacker != tag:
            continue
        blockers = {
            "absent": block(target, "exists = no"),
            "subject": block(target, "is_subject = yes"),
            "at_war": block(target, "has_war = yes"),
            "same_faction": block(target, same_campaign_faction(tag)),
            "truce": block(target, f"has_truce_with = {tag}"),
            "non_aggression": block(target, f"has_non_aggression_pact_with = {tag}"),
            "border": block("NOT", campaign_border(tag, target)),
        }
        for reason, trigger in blockers.items():
            diagnostics += condition_effect(trigger, campaign_log(tag, f"UNION_TARGET_BLOCKED target={target} reason={reason}"))
    no_target = condition_effect(f"has_global_flag = ktits_debug\nNOT = {{ has_country_flag = {marker} }}",
        campaign_log(tag, "UNION_CAMPAIGN_NO_TARGET") + diagnostics
        + f"set_country_flag = {{ flag = {marker} value = 1 days = 30 }}\n")
    return condition_effect(f"tag = {tag}\n{extra}{timing}", "".join(declarations) + block("else", no_target))


historical_campaigns = historical_campaign("AFR", "X06", ("afr_congress", "afr_campaign"))
historical_campaigns += historical_campaign(
    "X06", "AFR", ("x06_republic",),
    "has_government = communism\n"
    "NOT = { has_game_rule = { rule = ktits_x06_paths option = INDEPENDENT_REPUBLIC } }\n")
campaign_ready = f"is_ai = yes\n{INDEPENDENT}\nhas_war = no\nNOT = {{ has_country_flag = {CAMPAIGN_COOLDOWN} }}"
effects += block(P + "campaign_tick", condition_effect(campaign_ready, historical_campaigns))
on_actions += block("on_weekly", block("effect", weekly_authority)) + "}\n"

war_visibility = any_of((completed("land"), "AND = { " + completed("afr_opposition") + " FROM = { tag = X06 } }"))
has_other_union_goal = block("any_other_country", f"{COUNTRY}\n" + block("ROOT", has_union_goal("PREV")))
historic_war = (f"{HISTORICAL_UNIFIER}\nis_neighbor_of = FROM\n"
                "strength_ratio = { tag = FROM ratio > 1.15 }\n"
                + block("NOT", has_other_union_goal))
war_ai = "factor = 2\n" + block("modifier", f"factor = 12\n{historic_war}")
war_ai += block("modifier", "factor = 0\n" + any_of(("has_war = yes", block("NOR",
    block("AND", historic_war) + block("AND", f"NOT = {{ {HISTORICAL_UNIFIER} }}\n"
                                       "strength_ratio = { tag = FROM ratio > 1.5 }")))))
decisions += decision("prepare_war", "Подготовить объединительную войну",
    "В штабе разложили карты бывших областей и составили план возвращения земель под одну власть.",
    75, INDEPENDENT + "\n" + rival("FROM"), wargoal(P + "union_goal", "FROM"),
    war_ai,
    target=f"{COUNTRY}\n{rival('ROOT')}\n{block('any_owned_state', WAR_STATE)}",
    visible=war_visibility)
decisions += decision("finish_union", "Завершить объединение",
    "На карте больше нет границ между областями: правительство объявляет страну восстановленной.",
    50, DIRECT, "\n".join(f"add_state_core = {sid}" for sid in STATES) + f"\nset_country_flag = {UNITED}\n"
    + condition_effect(f"has_idea = {UNION_MORALE}", f"remove_ideas = {UNION_MORALE}"),
    "factor = 60", visible=f"NOT = {{ has_country_flag = {UNITED} }}\n{DIRECT}")


def diplomacy_event(number, title, description, accept, decline, accept_condition, reward, ai_accept, ai_decline):
    eid = f"ktits_kytai.{number}"
    for suffix, value in (("t", title), ("d", description), ("a", accept), ("b", decline)):
        localize(eid + "." + suffix, value)
    pending = f"has_country_flag = {{ flag = {PENDING}_@FROM value = {number} }}"
    clear = f"clr_country_flag = {PENDING}_@FROM"
    refusal = f"{clear}\nset_country_flag = {{ flag = {COOLDOWN}_@FROM days = 180 }}"
    # The first option is the game's fallback when a player leaves the event unanswered.
    outcomes = block("option", f"name = {eid}.b\n" + block("ai_chance", ai_decline)
                     + condition_effect(pending, refusal))
    outcomes += block("option", f"name = {eid}.a\n" + block("trigger", pending + "\n" + accept_condition)
                      + block("ai_chance", ai_accept) + clear + "\n" + reward)
    return block("country_event", f"id = {eid}\ntitle = {eid}.t\ndesc = {eid}.d\nis_triggered_only = yes\ntimeout_days = 14\n"
                 + outcomes)


events += diplomacy_event(3, "Договор об общей стране",
    "Посланник государства [FROM.GetName] ([FROM.GetTag], [FROM.Capital.GetName]) предлагает передать ему руководство внешней политикой и армией. В обмен он обещает защиту и место за столом будущего объединения.",
    "Принять договор", "Отказаться", f"{DIPLOMATIC}\nFROM = {{ {DIPLOMATIC} }}",
    "FROM = { puppet = ROOT }",
    "factor = 20 modifier = { factor = 3 strength_ratio = { tag = FROM ratio < 0.6 } }", "factor = 80")
events += diplomacy_event(4, "Генерал предлагает признать центр",
    "Делегация государства [FROM.GetName] ([FROM.GetTag], [FROM.Capital.GetName]) привезла соглашение о подчинении. Подпись правительства оставит генерала во главе его области.",
    "Принять подчинение", "Отказать генералу", f"{RECOGNITION}\nFROM = {{ {DIPLOMATIC} {NEUTRAL} {completed('agreement')} }}",
    "puppet = FROM\n" + "".join(condition_effect(f"tag = {tag}", block("FROM", f"set_country_flag = {RECOGNIZED}_{tag}"))
                                     for tag in KYT),
    "factor = 80", "factor = 20")
events += diplomacy_event(5, "Последняя граница",
    "Центр предлагает присоединить нашу область напрямую. Местные власти обсуждают, готовы ли они передать ему управление.",
    "Согласиться", "Сохранить нынешний статус",
    f"{COUNTRY}\nis_subject_of = FROM\nhas_war = no\nFROM = {{ {DIPLOMATIC} }}",
    "FROM = { annex_country = { target = ROOT transfer_troops = yes } }",
    "factor = 70 modifier = { factor = 2 FROM = { ktits_kytai_historical_unifier = yes } }", "factor = 30")
events += diplomacy_event(6, "Договор с Бэйчжао",
    "Посланник из Бэйчжао привёз соглашение. Генерал сохранит пост и управление областью, а внешняя политика перейдёт к центру.",
    "Подписать и признать власть центра", "Отказаться от договора",
    LOYAL_GENERAL + "\n" + block("FROM", LOYAL_OFFER),
    f"FROM = {{ puppet = ROOT }}\nset_country_flag = {RECOGNIZED}_AFR", "factor = 90", "factor = 10")


strategies = ""
for target in KYT:
    can_attack = ("is_subject = no\n" + block("NOR", "\n".join(f"{key} = {target}" for key in
                  ("is_in_faction_with", "has_truce_with", "has_non_aggression_pact_with"))))
    peace_and_goal = (f"has_war = no\nis_neighbor_of = {target}\n{has_union_goal(target)}\n"
                      f"strength_ratio = {{ tag = {target} ratio > 1.15 }}")
    fighting = f"has_war_with_wargoal_against = {{ target = {target} type = {P}union_goal }}"
    enable = (f"{HISTORICAL_UNIFIER}\nNOT = {{ tag = {target} }}\n{can_attack}"
              + block(target, INDEPENDENT) + any_of((block("AND", peace_and_goal), fighting)))
    body = block("enable", enable) + "abort_when_not_enabled = yes\n"
    for kind, value in (("prepare_for_war", 150), ("declare_war", 200), ("conquer", 200)):
        body += block("ai_strategy", f"type = {kind}\nid = {target}\nvalue = {value}")
    strategies += block(P + "historical_union_" + target.lower(), body)
write("common/ai_strategy/ktits_kytai_unity.txt", strategies)


goals = ""
for key, title, description, states in (
    ("union_goal", "Объединение областей Кытая", "Возвращение национальных областей Кытая под одну власть.",
     f"{REGION_STATE}\nis_core_of = PREV\nis_owned_by = PREV\nis_controlled_by = PREV"),
    ("border_goal", "Приграничные требования Кытая", "Спор за земли вдоль сухопутной границы Кытая.",
     "is_owned_by = PREV\nis_controlled_by = PREV\n" + BORDER_STATE),
):
    goal = P + key
    localize(goal, title, description)
    localize(goal + "_short_desc", description)
    goals += block(goal, "allowed = { always = no }\n" + block("take_states", states)
                   + "take_states_cost = -20\nexpire = 730\nthreat = 2")

write("events/ktits_kytai_unity.txt", events)
write("common/on_actions/ktits_kytai_unity.txt", on_actions)
write("common/scripted_triggers/ktits_kytai_unity.txt", triggers)
write("common/scripted_effects/ktits_kytai_unity.txt", effects)
write("common/decisions/ktits_kytai_unity.txt", block(CATEGORY, decisions))
write("common/wargoals/ktits_kytai_unity.txt", block("wargoal_types", goals))
write_ai_rules()
for lang in ("russian", "english"):
    entries = ru if lang == "russian" else [(key, L.translit(value)) for key, value in ru]
    L.write_yml(str(mod / f"localisation/{lang}/ktits_kytai_unity_l_{lang}.yml"), lang, entries)
print(f"Kytai unity: {len(FOCUS_TEXT) + len(AFR_DEVELOPMENT)} focuses, 8 decisions, 6 events and 2 limited wargoals")
