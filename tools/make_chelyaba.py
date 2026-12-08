"""Build Chelyaba's national focuses, technical index and factory oversight."""
import argparse
from collections import defaultdict, deque
import random
import re
from pathlib import Path

import lore_data as L
from make_regional_focuses import focus_text, write


P = "ktits_clb_"
BEGIN = "# BEGIN KTITS CHELYABA FOCUSES"
END = "# END KTITS CHELYABA FOCUSES"
HISTORY_MARK = "# ktits chelyaba characters"
INDEX = P + "technical_index"
PRESSURE = P + "pressure"
CONTROL = "is_owned_and_controlled_by = ROOT is_core_of = ROOT"
POLITICAL_PATHS = {
    "fascism": ("Перебрать состав охраны", 25, "Виктор Аркадьевич Седов", "fascism_ideology"),
    "communism": ("Заводские комитеты", 30, "Алексей Петрович Гранов", "marxism"),
    "democratic": ("Общее собрание города", 35, "Елена Михайловна Лебедева", "conservatism"),
    "neutrality": ("Подтвердить полномочия Иванова", 80, "", "technocracy"),
}


def block(key, body):
    return f"{key} = {{ {body} }}"


def negate(condition):
    return block("NOT", condition)


def either(*conditions):
    return block("OR", " ".join(conditions))


def when(condition, effect):
    return block("if", f"{block('limit', condition)} {effect}")


def done(key):
    return f"has_completed_focus = {P + key}"


def change(var, amount):
    return (block("add_to_variable", f"var = {var} value = {amount}")
            + " " + block("clamp_variable", f"var = {var} min = 0 max = 100"))


def minimum(var, amount):
    return block("check_variable", f"var = {var} value = {amount} compare = greater_than_or_equals")


def equipment(kind, amount):
    return block("add_equipment_to_stockpile", f"type = {kind}_equipment_1 amount = {amount} producer = ROOT")


def trains(amount):
    return equipment("train", amount)


def research(suffix, category):
    return block("add_tech_bonus", f"name = {P + suffix} bonus = 0.5 uses = 1 category = {category}")


def timed(idea, days):
    return block("add_timed_idea", f"idea = {P + idea} days = {days}")


def route(graph, start, target):
    queue = deque([start])
    previous = {start: None}
    while queue and target not in previous:
        province = queue.popleft()
        for neighbor in sorted(graph[province]):
            if neighbor not in previous:
                previous[neighbor] = province
                queue.append(neighbor)
    if target not in previous:
        raise ValueError(f"No internal Chelyaba railway route from {start} to {target}")
    path = []
    step = target
    while step is not None:
        path.append(step)
        step = previous[step]
    return tuple(reversed(path))


def build(mod):
    info = L.load_mod(mod)
    tags = {lore: tag for tag, lore in info["tag2lore"].items()}
    clb, sov = tags["CLB"], tags["SVS"]
    states = info["states"]
    own = {sid: state for sid, state in states.items() if state["owner"] == clb}
    names, _, _ = L.assign_state_names(info, "lore", random.Random(0))
    named = {names[sid]: sid for sid in own}
    capital, coal, steel, new_city = (named[city] for city in ("Челябинск", "Угольдар", "Тяжпромск", "Нью-Челябинск"))
    province_state = {prov: sid for sid, state in states.items() for prov in state["provs"]}
    own_provinces = {p for state in own.values() for p in state["provs"]}
    graph = defaultdict(set)
    border = set()
    for a, b in L.province_adjacency(mod):
        if a in own_provinces and b in own_provinces:
            graph[a].add(b)
            graph[b].add(a)
        for inside, outside in ((a, b), (b, a)):
            neighbor = states.get(province_state.get(outside))
            if inside in own_provinces and neighbor and neighbor["owner"] == sov:
                border.add(province_state[outside])
    if not border:
        raise ValueError("Chelyaba and the Soviet Union have no common border on the exported map")

    def city_province(sid):
        return max(states[sid]["vps"], key=lambda vp: (vp[1], -vp[0]))[0]

    def control(*state_ids):
        return " ".join(block(sid, CONTROL) for sid in state_ids)

    home = control(capital, coal, steel, new_city)

    def construction(sid, amount, kind="industrial_complex"):
        return block(sid, when(CONTROL, f"add_extra_state_shared_building_slots = {amount} "
                               + block("add_building_construction", f"type = {kind} level = {amount} instant_build = yes")))

    def railway(sid):
        path = route(graph, city_province(capital), city_province(sid))
        through = sorted({province_state[p] for p in path})
        effect = block("build_railway", "level = 3 " + block("path", " ".join(map(str, path))))
        return effect, control(*through)

    loc = {}
    focuses = []
    descriptions = focus_text("Chelyaba-Focus-Tree.md")

    def focus(key, title, x, y, reward, parent=None, condition="", exclusive=(), icon="production", ai="factor = 12"):
        fid = P + key
        days, description = descriptions[title]
        loc[fid], loc[fid + "_desc"] = title, description
        fields = [f"id = {fid}", f"icon = GFX_goal_generic_{icon}", f"x = {x}", f"y = {y}", f"cost = {days // 7}"]
        fields.append(block("prerequisite", f"focus = {P + parent}") if parent
                      else block("allow_branch", f"original_tag = {clb}"))
        if condition:
            fields += [block("available", condition), "cancel_if_invalid = yes", "continue_if_invalid = no"]
        if exclusive:
            fields.append(block("mutually_exclusive", " ".join(f"focus = {P + f}" for f in exclusive)))
        fields += [block("completion_reward", reward), block("ai_will_do", ai)]
        focuses.append("\tfocus = {\n\t\t" + "\n\t\t".join(fields) + "\n\t}")

    def focus_line(parent, x, y, rows):
        for offset, (key, title, reward, condition) in enumerate(rows):
            focus(key, title, x, y + offset, reward, parent, condition)
            parent = key

    independent = "is_subject = no"
    conflict = (
        f"{independent} country_exists = {sov} {sov} = {{ is_subject = no has_capitulated = no }} "
        f"is_neighbor_of = {sov} NOR = {{ is_in_faction_with = {sov} has_war_with = {sov} }}"
    )
    peace_guards = f"NOR = {{ has_truce_with = {sov} has_non_aggression_pact_with = {sov} }}"
    hostile = f"{conflict} {peace_guards} {negate(f'has_wargoal_against = {sov}')}"
    allied = f"country_exists = {sov} is_in_faction_with = {sov}"
    soviet_integrity = "ktits_sov_integrity"

    def adjust_soviet(amount):
        return when(f"has_variable = {soviet_integrity}", change(soviet_integrity, amount))

    rule = P + "path"
    focus("government", "Доклад правлению", 113, 7, "add_political_power = 50", ai="factor = 1000")
    faction_weights = ("fascism", "communism", "democratic", "neutrality")
    first = ("fascist_preparation", "worker_committees", "city_meeting", "technocracy")
    preparations = (
        "add_popularity = { ideology = fascism popularity = 0.10 } " + change(PRESSURE, 15),
        "add_popularity = { ideology = communism popularity = 0.10 }",
        "add_popularity = { ideology = democratic popularity = 0.10 }",
        "add_political_power = 35 " + change(INDEX, 5),
    )
    columns = (104, 110, 116, 122)
    for ideology, key, reward, x in zip(faction_weights, first, preparations, columns):
        title, weight, _, _ = POLITICAL_PATHS[ideology]
        alternatives = tuple(k for k in first if k != key)
        other_rules = either(*(block("has_game_rule", f"rule = {rule} option = {i}") for i in faction_weights if i != ideology))
        ai = f"factor = {weight} modifier = {{ factor = 0 {other_rules} }}"
        ai += f" modifier = {{ factor = {400 / weight:g} has_game_rule = {{ rule = {rule} option = {ideology} }} }}"
        condition = independent + " has_government = neutrality"
        focus(key, title, x, 8, reward, "government", condition, alternatives, "political_pressure", ai)

    def government(ideology):
        return f"{independent} has_government = {ideology}"

    def transfer_power(ideology):
        leader = POLITICAL_PATHS[ideology][3]
        elections = "yes" if ideology == "democratic" else "no"
        return (block("set_politics", f"ruling_party = {ideology} elections_allowed = {elections}")
                + " " + block("promote_character", f"character = {P + ideology}_leader ideology = {leader}"))

    before = government("neutrality")
    f = government("fascism")
    c = government("communism")
    d = government("democratic")
    n = government("neutrality") + " has_country_leader_ideology = technocracy"
    claims = " ".join(block(sid, when(f"is_owned_by = {sov}", f"add_claim_by = {clb}")) for sid in sorted(border))
    captured = either(*(block(sid, "is_owned_and_controlled_by = ROOT") for sid in sorted(border)))
    focus_line(first[0], columns[0], 9, (
        ("coup", "Захват правления", transfer_power("fascism") + " add_stability = -0.05 " + change(PRESSURE, 15), before),
        ("dossiers", "Свести северные досье", timed("dossier_effect", 180), f),
        ("undermine", "Разлад за Уруром", "add_political_power = 15", f),
        ("mobilize", "Северный мобилизационный график", "add_war_support = 0.05 " + trains(20), f),
        ("ultimatum", "Военный ультиматум", claims + " " + block("create_wargoal", f"type = annex_everything target = {sov}"),
         f + " " + hostile + f" has_country_flag = {P}operation_completed"),
        ("front_trains", "Поезда северного фронта", trains(30) + " " + timed("front_supply", 365), f),
        ("occupation", "Управление захваченными узлами", "add_political_power = 15 " + timed("occupied_nodes", 365), f + " " + captured),
    ))
    focus_line(first[1], columns[1], 9, (
        ("workers_power", "Власть рабочих советов", transfer_power("communism") + " add_stability = 0.03", before),
        ("soviet_letter", "Письмо в Ваньград", block(sov, block("add_opinion_modifier", f"target = {clb} modifier = {P}soviet_opinion")), c),
        ("joint_staff", "Общий союзный штаб", "add_political_power = 15", c),
        ("deliveries", "Единый план поставок", construction(steel, 2), c + " " + allied + " " + control(steel)),
        ("technologists", "Обмен технологами", research("technologists", "industry") + " " + change(INDEX, 8), c),
        ("allied_reserve", "Союзный резерв", equipment("infantry", 1000) + " " + trains(30), c),
        ("joint_orders", "Совместная программа цехов", construction(capital, 2, "arms_factory")
         + " " + block(sov, adjust_soviet(4)), c + " " + allied + " " + control(capital)),
    ))
    focus_line(first[2], columns[2], 9, (
        ("elected_board", "Выборное правление", transfer_power("democratic") + " add_stability = 0.05", before),
        ("oversight", "Наблюдатели в комиссиях", change(PRESSURE, -25) + " add_stability = 0.05", d),
        ("self_rule", "Городское самоуправление", construction(new_city, 2), d + " " + control(new_city)),
        ("public_estimate", "Открытая смета перевозок", change(INDEX, 10) + " add_political_power = 35", d),
        ("shop_safety", "Служба безопасности цехов", change(PRESSURE, -15) + " add_stability = 0.04", d),
        ("housing", "Жилищные мастерские", construction(capital, 2), d + " " + control(capital)),
        ("public_mandate", "Мандат промышленных округов", f"add_ideas = {P}public_mandate_idea", d),
    ))
    focus_line(first[3], columns[3], 9, (
        ("statute", "Устав технического правления", "add_stability = 0.05 " + change(INDEX, 10), n),
        ("engineers", "Главные инженеры округов", research("engineers", "industry"), n),
        ("steel_quality", "Контроль качества плавок", change(INDEX, 8) + " " + construction(steel, 2, "arms_factory"),
         n + " " + control(steel)),
        ("renewal", "Долгий план обновления", construction(coal, 2), n + " " + control(coal)),
        ("peace_reserve", "Резерв мирного времени", trains(25) + " " + equipment("motorized", 100), n),
        ("timetable", "Согласование заводских графиков", change(INDEX, 10) + " add_political_power = 25", n),
        ("industrial_standard", "Единый промышленный стандарт", f"add_ideas = {P}standard_idea", n),
    ))

    focus("industry", "Ведомость мощностей", 130, 7, change(INDEX, 5))
    focus_line("industry", 128, 8, (
        ("coal", "Подача угля", construction(coal, 2), control(coal)),
        ("steel", "Сталеплавильные цеха", construction(steel, 2, "arms_factory"), control(steel)),
        ("furnaces", "Переоснащение печей", construction(steel, 2, "arms_factory") + " " + research("furnaces", "industry"),
         control(steel) + " " + minimum(INDEX, 45)),
        ("design_bureaus", "Проектные бюро", "add_research_slot = 1", ""),
    ))
    focus_line("industry", 132, 8, (
        ("workshops", "Городские мастерские", construction(capital, 2), control(capital)),
        ("machine_tools", "Новые станочные линии", construction(new_city, 2), control(new_city)),
        ("power", "Узлы промышленного питания", change(INDEX, 10) + " " + research("power", "electronics"), ""),
    ))

    focus("railways", "Главное управление путей", 140, 7, trains(15) + " add_political_power = 25")
    focus_line("railways", 138, 8, (
        ("coal_rail", "Угольная магистраль", *railway(coal)),
        ("steel_rail", "Тяжпромская магистраль", *railway(steel)),
        ("city_rail", "Линия Нью-Челябинска", *railway(new_city)),
        ("rail_reserve", "Железнодорожный резерв", trains(40) + " " + timed("rail_supply", 365), minimum(INDEX, 35)),
    ))
    focus_line("railways", 142, 8, (
        ("locomotives", "Паровозные мастерские", trains(30), ""),
        ("freight", "Грузовые составы", trains(20) + " " + equipment("motorized", 100), ""),
        ("diversions", "Обходные графики снабжения", timed("rail_supply", 365) + " " + change(INDEX, 8), ""),
    ))

    focus("apparatus", "Управление заводского надзора", 150, 7, "add_political_power = 25")
    no_exception = negate(done("oversight"))
    focus_line("apparatus", 148, 8, (
        ("guards", "Охрана предприятий", change(PRESSURE, 10) + " add_war_support = 0.03", no_exception),
        ("archive", "Межведомственный архив", change(PRESSURE, 10) + " add_political_power = 35", no_exception),
    ))
    focus_line("apparatus", 152, 8, (
        ("complaints", "Комиссии по жалобам", change(PRESSURE, -10) + " add_stability = 0.02", ""),
        ("reviews", "Ревизия дел", change(PRESSURE, -10) + " add_political_power = 25", ""),
        ("limits", "Разграничение полномочий", change(PRESSURE, -10) + " add_stability = 0.04", ""),
    ))
    tree = mod / "common/national_focus/generic.txt"
    original = tree.read_text(encoding="utf-8-sig")
    chunk = "\n".join((BEGIN, *focuses, END, ""))
    updated, count = re.subn(rf"(?ms)^{BEGIN}\n.*?^{END}\n", lambda _: chunk, original, count=1)
    if not count:
        end = original.rindex("}")
        updated = original[:end] + chunk + original[end:]
    tree.write_text(updated, encoding="utf-8", newline="\n")

    # The independent programme is initialized once, also in saves predating this generator.
    initial_values = "".join(when(negate(f"has_variable = {var}"), block("set_variable", f"var = {var} value = {amount}")) + "\n"
                             for var, amount in ((INDEX, 30), (PRESSURE, 15)))
    fear = f"{P}factory_fear"
    reconcile = (when(f"{minimum(PRESSURE, 60)} {negate('has_idea = ' + fear)}", f"add_ideas = {fear}")
                 + " " + block("else_if", f"limit = {{ has_idea = {fear} {negate(minimum(PRESSURE, 60))} }} remove_ideas = {fear}"))
    write(mod, f"common/scripted_effects/{P}policy.txt",
          f"{P}initialize = {{\n{initial_values}}}\n{P}reconcile_pressure = {{ {reconcile} }}\n")
    startup = when(f"country_exists = {clb}", block(clb, f"{P}initialize = yes "
                   + when(negate(f"has_country_flag = {P}opening_seen"), f"country_event = {{ id = {P}events.1 }}")))
    accrual = when(done("industry") + " " + home, change(INDEX, 2))
    monthly = when(f"original_tag = {clb}", f"{P}initialize = yes {accrual} {P}reconcile_pressure = yes")
    write(mod, f"common/on_actions/{P}policy.txt",
          f"on_actions = {{\n    on_startup = {{ effect = {{ {startup} }} }}\n"
          f"    on_monthly = {{ effect = {{ {monthly} }} }}\n}}\n")

    category_rows = {
        "index_decisions": ("Технократический индекс",
                            f"Реестр показывает [?{INDEX}|0] из 100. Четыре действующих промышленных города дают +2 в месяц.",
                            done("industry")),
        "apparatus_decisions": ("Репрессивный аппарат",
                                f"Давление ведомства: [?{PRESSURE}|0] из 100. От 60 действует «Страх в цехах».",
                                done("apparatus")),
        "soviet_campaign": ("Дела за Уруром", "Правление держит северные донесения отдельно от местных дел.", f + " " + done("undermine")),
        "soviet_treaty": ("Советский союзный договор", "Заводские комитеты ждут ответа на письмо из Челябинска.", c + " " + done("joint_staff")),
    }
    categories = {}
    for key, (title, description, visible) in category_rows.items():
        loc[P + key], loc[P + key + "_desc"] = title, description
        categories[key] = (f"{P + key} = {{ icon = generic_propaganda allowed = {{ original_tag = {clb} }} "
                           f"visible = {{ {visible} }} }}\n")
    write(mod, f"common/decisions/categories/{P}policy.txt", "".join(categories.values()))
    decisions = defaultdict(list)

    def decision(category, key, title, description, cost, effect, condition="", cooldown=None, ai="factor = 1"):
        fid = P + key
        loc[fid], loc[fid + "_desc"] = title, description
        condition = category_rows[category][2] + " " + condition
        eligibility = f"available = {{ {condition} }}"
        timing = "fire_only_once = yes" if cooldown is None else f"days_re_enable = {cooldown}"
        decisions[category].append(
            f"    {fid} = {{ icon = generic_propaganda cost = {cost} {timing} {eligibility}\n"
            f"        complete_effect = {{ {when(condition, effect)} }} ai_will_do = {{ {ai} }} }}\n")

    decision("index_decisions", "audit", "Ревизия станочного парка",
             "На предприятия приходят ревизоры с общим списком станков.", 35, change(INDEX, 8), home, 120)
    decision("index_decisions", "repair_teams", "Ремонтные бригады",
             "Заводы на время передают бригады в общий резерв. Расходуется 20 пунктов индекса.", 30,
             change(INDEX, -20) + " " + timed("repair_bonus", 120), minimum(INDEX, 20), 120,
             "factor = 1 modifier = { factor = 0 has_war = no }")
    decision("apparatus_decisions", "emergency", "Чрезвычайные полномочия",
             "Ведомство требует права самостоятельно закрывать дела.", 40,
             change(PRESSURE, 15) + f" add_stability = -0.03 {P}reconcile_pressure = yes", no_exception, 120,
             f"factor = 1 modifier = {{ factor = 0 NOT = {{ has_government = fascism {negate(minimum(PRESSURE, 40))} }} }}")
    decision("apparatus_decisions", "review_case", "Проверить дело в комиссии",
             "Дело возвращают на повторное слушание с участием представителей заводов.", 30,
             change(PRESSURE, -15) + f" add_stability = 0.02 {P}reconcile_pressure = yes", minimum(PRESSURE, 15), 120,
             f"factor = 1 modifier = {{ factor = 0 NOT = {{ {minimum(PRESSURE, 60)} }} }}")

    sabotage = conflict + " " + minimum(PRESSURE, 40)
    for key, title, description, idea, duration in (
        ("discord", "Срыв заводских заказов", "Из-за противоречивых распоряжений часть советских заводов теряет заказы.", "soviet_disruption", 120),
        ("transport", "Перебои в графиках", "Сводки перевозок по разные стороны Урура больше не сходятся.", "soviet_congestion", 90),
    ):
        decision("soviet_campaign", key, title, description, 45,
                 f"set_country_flag = {P}operation_completed " + block(
                     sov, f"add_stability = -0.02 {adjust_soviet(-6)} {timed(idea, duration)}"), sabotage)
    decision("soviet_campaign", "launch_offensive", "Начать северное наступление",
             "Штаб передаёт приказ начать наступление за Уруром.", 0,
             block("declare_war_on", f"target = {sov} type = annex_everything"),
             f"{conflict} {peace_guards} {done('ultimatum')} has_wargoal_against = {sov}",
             ai="factor = 50 modifier = { factor = 0 has_war = yes }")

    soviet_host = (
        f"country_exists = {sov} {sov} = {{ is_subject = no has_government = communism "
        f"NOT = {{ ktits_ally_barred = yes }} "
        f"OR = {{ ktits_ally_can_found = yes is_faction_leader = yes "
        f"any_allied_country = {{ is_faction_leader = yes has_government = communism NOT = {{ has_war_with = {clb} }} }} }} }}"
    )
    treaty = (f"{soviet_host} is_in_faction = no NOR = {{ has_war_with = {sov} "
              f"ktits_ally_barred = yes has_country_flag = {P}envoys_sent }}")
    decision("soviet_treaty", "ask_treaty", "Предложить военный союз",
             "В Ваньград отправляют текст будущего союзного договора.", 25,
             f"set_country_flag = {{ flag = {P}envoys_sent days = 120 }} "
             + block(sov, f"country_event = {{ id = {P}events.2 }}"), treaty, 120,
             "factor = 10")
    write(mod, f"common/decisions/{P}policy.txt", "\n".join(
        f"{P + category} = {{\n" + "".join(rows) + "}\n" for category, rows in decisions.items()))

    ideas = {
        "factory_fear": ("Страх в цехах", "Открытые собрания смен становятся всё короче, а ошибки предпочитают скрывать.",
                         "stability_factor = -0.10 industrial_capacity_factory = -0.05"),
        "repair_bonus": ("Ремонтные бригады", "Мастеров временно собирают в общие выездные бригады.", "repair_speed_factor = 0.10"),
        "dossier_effect": ("Северные досье", "В заводских архивах раскладывают гражданские сводки Ваньграда.", "civilian_intel_factor = 0.10"),
        "front_supply": ("Поезда северного фронта", "Для воинских грузов действуют отдельные графики отправления.", "supply_consumption_factor = -0.08"),
        "rail_supply": ("Резервные графики", "На обходных путях заранее выделены окна под новые составы.", "supply_consumption_factor = -0.05"),
        "occupied_nodes": ("Комендатуры станций", "Коменданты держат железнодорожные мастерские под собственным надзором.",
                           "resistance_damage_to_garrison = -0.10"),
        "soviet_disruption": ("Перебои с заводскими заказами", "Областные ведомства возвращают друг другу несогласованные наряды.",
                              "industrial_capacity_factory = -0.05"),
        "soviet_congestion": ("Сбои перевозок", "Станции держат составы, пока в Ваньграде уточняют расписание.",
                              "supply_consumption_factor = 0.08"),
        "public_mandate_idea": ("Мандат промышленных округов", "Расходы на городское строительство обсуждают на открытых заседаниях.",
                                "production_speed_industrial_complex_factor = 0.05 stability_factor = 0.03"),
        "standard_idea": ("Единый промышленный стандарт", "Новые чертежи действуют по всей сети заводов.",
                          "industrial_capacity_factory = 0.08 research_speed_factor = 0.03"),
    }
    idea_rows = []
    for key, (title, description, modifier) in ideas.items():
        loc[P + key], loc[P + key + "_desc"] = title, description
        idea_rows.append(f"{P + key} = {{ picture = generic_political_support allowed = {{ always = no }} modifier = {{ {modifier} }} }}")
    write(mod, f"common/ideas/{P}policy.txt", "ideas = { country = {\n" + "\n".join(idea_rows) + "\n} }\n")

    def event(number, title, description, options, immediate=""):
        eid = f"{P}events.{number}"
        loc[eid + ".t"], loc[eid + ".d"] = title, description
        rows = [f"id = {eid}", f"title = {eid}.t", f"desc = {eid}.d", "is_triggered_only = yes"]
        if immediate:
            rows.append(block("immediate", immediate))
        for letter, name, chance, effect in options:
            key = eid + "." + letter
            loc[key] = name
            rows.append(block("option", f"name = {key} ai_chance = {{ factor = {chance} }} {effect}"))
        return "country_event = {\n    " + "\n    ".join(rows) + "\n}\n"

    opening = event(1, "Смена у домен",
                    "У домен меняются рабочие смены. Станции выводят составы на главные пути, а Иванов требует к утру новые ведомости. "
                    "Заводы Челябы ждут общего плана, и каждое ведомство готовит для правления свой.",
                    (("a", "Открыть смену", 100, ""),), f"set_country_flag = {P}opening_seen")
    can_join = (f"country_exists = {clb} {clb} = {{ {c} is_in_faction = no "
                f"NOR = {{ has_war_with = {sov} ktits_ally_barred = yes }} }} "
                f"is_subject = no has_government = communism NOT = {{ ktits_ally_barred = yes }}")
    accept = when("ktits_ally_can_found = yes",
                  "create_faction_from_template = ktits_alliance_template " + f"add_to_faction = {clb}")
    accept += " " + block("else_if", f"limit = {{ is_faction_leader = yes }} add_to_faction = {clb}")
    accept += " " + block("else", block("every_allied_country",
                                       f"limit = {{ is_faction_leader = yes has_government = communism "
                                       f"NOT = {{ has_war_with = {clb} }} }} add_to_faction = {clb}"))
    treaty_event = event(2, "Договор из Челябинска",
                         "Челябинские комитеты предлагают объединить штабы и поставки. В Ваньграде обсуждают, принять ли заводскую республику в военный союз.",
                         (("a", "Подписать договор", 90, when(can_join, accept)), ("b", "Отклонить предложение", 10, "")))
    write(mod, f"events/{P}events.txt", f"add_namespace = {P}events\n\n{opening}\n{treaty_event}")

    loc[P + "soviet_opinion"] = "Письмо из Челябинска"
    write(mod, f"common/opinion_modifiers/{P}policy.txt",
          f"opinion_modifiers = {{ {P}soviet_opinion = {{ value = 30 months = 12 }} }}\n")
    loc[rule] = "Политический путь Челябы"
    options = [
        ("default", "По умолчанию", "Правление сохраняет начальное преимущество технократов."),
        ("fascism", "Захват правления", "ИИ ведёт фашистский аппарат к захвату власти и войне с СССР."),
        ("communism", "Власть рабочих советов", "ИИ создаёт рабочие советы и ищет военный союз с СССР."),
        ("democratic", "Выборное правление", "ИИ развивает городские советы и вводит надзор за ведомствами."),
        ("neutrality", "Техническое правление", "ИИ сохраняет технократию и обновляет тяжёлые заводы."),
    ]
    rule_rows = []
    for key, title, description in options:
        loc[rule + "_" + key], loc[rule + "_" + key + "_desc"] = title, description
        rule_rows.append(f"option = {{ name = {key} text = {rule}_{key} desc = {rule}_{key}_desc "
                         f"{'default = yes' if key == 'default' else ''} }}")
    write(mod, f"common/game_rules/{P}path.txt", f"{rule} = {{ name = {rule} group = RULE_GROUP_AI_BEHAVIOR\n"
          + "\n".join(rule_rows) + "\n}\n")

    character_rows = []
    recruits = []
    for ideology, (_, _, name, leader_ideology) in POLITICAL_PATHS.items():
        if not name:
            continue
        key = P + ideology + "_leader"
        loc[key] = name
        character_rows.append(f"{key} = {{ name = {key} country_leader = {{ ideology = {leader_ideology} traits = {{ }} }} }}")
        recruits.append(f"recruit_character = {key}")
    write(mod, f"common/characters/{P}leaders.txt", "characters = {\n" + "\n".join(character_rows) + "\n}\n")
    history, = (mod / "history/countries").glob(f"{clb} - *.txt")
    raw_history = history.read_bytes()
    base_history = re.sub(rf"(?m)^{HISTORY_MARK}\r?\n(?:recruit_character = {P}\w+\r?\n?)+", "",
                          raw_history.decode("utf-8-sig"))
    encoding = "utf-8-sig" if raw_history.startswith(b"\xef\xbb\xbf") else "utf-8"
    history.write_bytes((base_history.rstrip() + "\n\n" + HISTORY_MARK + "\n" + "\n".join(recruits) + "\n").encode(encoding))
    assert len(focuses) == 55 and len(descriptions) == 55
    for language in ("russian", "english"):
        entries = [(key, (description if language == "russian" else L.translit(description)).replace("\n", r"\n"))
                   for key, description in loc.items()]
        L.write_yml(mod / f"localisation/{language}/{P}l_{language}.yml", language, entries)
    print(f"Chelyaba ({clb}): {len(focuses)} focuses, four government paths, technical index, apparatus and Soviet diplomacy")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mod", type=Path, default=Path(L.DEFAULT_MOD))
    build(parser.parse_args().mod)
