"""Generate Kytai's government, reunification diplomacy and focus branches."""
import argparse
import re
from pathlib import Path

from kytai_focus_data import FOCUS_TEXT, UNITY_FACTORIES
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
    condition_effect(COUNTRY, f"{P}tick = yes")))
on_actions += block("on_annex", block("effect", "".join(
    block(tag, condition_effect("exists = no", f"{P}tick = yes")) for tag in KYT)))
on_actions += "}\n"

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


def focus_ai(key):
    if key not in AI_PATH_BY_FOCUS:
        priority = {
            "afr_staff": 1000, "x06_opposition": 1000,
            "afr_order": 220, "x06_congress": 220,
            "land": 150, "delegates": 120,
        }
        return f"factor = {priority.get(key, 6)}"
    tag, option, weight = AI_PATH_BY_FOCUS[key]
    chosen = f"has_game_rule = {{ rule = ktits_{tag}_paths option = {option} }}"
    default = f"has_game_rule = {{ rule = ktits_{tag}_paths option = DEFAULT }}"
    return (f"factor = {weight}\n"
            + block("modifier", f"factor = 0\nNOR = {{ {chosen} {default} }}")
            + block("modifier", f"add = 1000\n{chosen}"))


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
focuses = focus("land", 140, 0, None, pp(25), branch=COUNTRY)
focuses += focus("delegates", 140, 1, "land", stab())
for x, (ideology, (entry, middle, end, _)) in zip(range(132, 149, 4), PATHS.items()):
    government = f"has_government = {ideology}"
    political_gates.append((entry, government))
    focuses += focus(entry, x, 2, "delegates", pp(25), prerequisite=government,
                     exclusive=tuple(other for other in political_roots if other != entry), once=True)
    if ideology == "neutrality":
        continue
    focuses += focus(middle, x, 3, entry, war_support(0.03) if ideology == "fascism" else stab(),
                     prerequisite=government, once=True)
    focuses += focus(end, x, 4, middle, pp(50), prerequisite=government, once=True)

NEUTRAL = "has_government = neutrality"
CENTRE_CANDIDATES = block("any_other_country", f"{P}recognition_candidate = yes")
RECOGNIZED_CENTRE = any_of(
    f"AND = {{ is_subject_of = {tag} has_country_flag = {RECOGNIZED}_{tag} }}" for tag in KYT)
focuses += focus("recognize", 147, 3, "neutral", pp(25),
                 prerequisite=f"{NEUTRAL}\n{DIP_STANCE}\n{CENTRE_CANDIDATES}",
                 exclusive=("independent",), once=True)
focuses += focus("agreement", 147, 4, "recognize", stab(), prerequisite=NEUTRAL, once=True)
focuses += focus("obligations", 147, 5, "agreement", factory("obligations"),
                 prerequisite=f"{NEUTRAL}\n{RECOGNIZED_CENTRE}", once=True)
focuses += focus("independent", 149, 3, "neutral", pp(25), exclusive=("recognize",),
                 prerequisite=f"{NEUTRAL}\n{INDEPENDENT}", once=True)
focuses += focus("headquarters", 149, 4, "independent", experience(), prerequisite=NEUTRAL, once=True)
focuses += focus("mandate", 149, 5, "headquarters", pp(50),
                 prerequisite=f"{NEUTRAL}\n{INDEPENDENT}", once=True)

focuses += focus("afr_staff", 157, 0, None, experience(), prerequisite=INDEPENDENT, branch="tag = AFR")
focuses += focus("afr_order", 157, 1, "afr_staff",
                 pp(50) + "\n" + condition_effect(VALID_CENTRE, f"{P}maintain_centre = yes"),
                 prerequisite=INDEPENDENT)
focuses += focus("afr_congress", 155, 2, "afr_order", stab(), exclusive=("afr_campaign",))
focuses += focus("afr_proposals", 155, 3, "afr_congress", pp(50))
focuses += focus("afr_joint", 155, 4, "afr_proposals", experience())
focuses += focus("afr_campaign", 159, 2, "afr_order", war_support(0.05), exclusive=("afr_congress",))
focuses += focus("afr_opposition", 159, 3, "afr_campaign", experience())
focuses += focus("afr_army", 159, 4, "afr_opposition", factory("afr_army"))

X06_COURSE = INDEPENDENT + "\nhas_government = communism"
focuses += focus("x06_opposition", 166, 0, None, pp(25), prerequisite=X06_COURSE, branch="tag = X06")
focuses += focus("x06_congress", 166, 1, "x06_opposition", stab(), prerequisite=X06_COURSE)
focuses += focus("x06_republic", 164, 2, "x06_congress", pp(25), prerequisite=X06_COURSE,
                 exclusive=("x06_independent",))
focuses += focus("x06_councils", 164, 3, "x06_republic", pp(50), prerequisite=X06_COURSE)
focuses += focus("x06_program", 164, 4, "x06_councils",
                 factory("x06_program") + war_support(0.03), prerequisite=X06_COURSE)
focuses += focus("x06_independent", 168, 2, "x06_congress", stab(0.05),
                 prerequisite=X06_COURSE, exclusive=("x06_republic",))
focuses += focus("x06_defence", 168, 3, "x06_independent", experience(), prerequisite=X06_COURSE)
focuses += focus("x06_own", 168, 4, "x06_defence", factory("x06_own"), prerequisite=X06_COURSE)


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
decisions += decision("offer_union", "Предложить объединение",
    "Посланники несут соседнему правительству договор о совместном будущем и просят ответа до того, как замолчат переговоры.",
    50, DIP_STANCE, send_proposal(3),
    "factor = 3 modifier = { factor = 0 NOT = { strength_ratio = { tag = FROM ratio > 1.2 } } }",
    target=f"{DIPLOMATIC}\n{PAIR_FREE}")
decisions += decision("offer_submission", "Предложить подчинение",
    "Посланники отправляются в соседнюю столицу с условиями, на которых генерал готов признать её власть.",
    0, f"{DIP_STANCE}\n{NEUTRAL}", send_proposal(4), "factor = 8",
    target=f"{RECOGNITION}\n{PAIR_FREE}", visible=completed("agreement"))
integration_wait = any_of(
    f"AND = {{ ROOT = {{ tag = {tag} }} has_country_flag = {{ flag = {SUBJECTION}_{tag} days > 179 }} }}"
    for tag in KYT)
decisions += decision("offer_integration", "Переговоры с подконтрольной областью",
    "Представители зависимой области обсуждают с центром условия полного объединения.",
    50, DIP_STANCE, send_proposal(5), "factor = 8",
    target=f"{INTEGRATION}\n{integration_wait}\n{PAIR_FREE}")

WAR_STATE = f"{REGION_STATE}\nis_core_of = PREV\nis_controlled_by = PREV"
war_visibility = any_of((completed("land"), "AND = { " + completed("afr_opposition") + " FROM = { tag = X06 } }"))
decisions += decision("prepare_war", "Подготовить объединительную войну",
    "В штабе разложили карты бывших областей и составили план возвращения земель под одну власть.",
    75, INDEPENDENT + "\n" + rival("FROM"), wargoal(P + "union_goal", "FROM"),
    "factor = 2 modifier = { factor = 0 OR = { has_war = yes NOT = { strength_ratio = { tag = FROM ratio > 1.5 } } } }",
    target=f"{COUNTRY}\n{rival('ROOT')}\n{block('any_owned_state', WAR_STATE)}",
    visible=war_visibility)
decisions += decision("finish_union", "Завершить объединение",
    "На карте больше нет границ между областями: правительство объявляет страну восстановленной.",
    50, DIRECT, "\n".join(f"add_state_core = {sid}" for sid in STATES) + f"\nset_country_flag = {UNITED}",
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
    "FROM = { annex_country = { target = ROOT transfer_troops = yes } }", "factor = 70", "factor = 30")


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
print(f"Kytai unity: {len(FOCUS_TEXT)} focuses, 7 decisions, 5 events and 2 limited wargoals")
