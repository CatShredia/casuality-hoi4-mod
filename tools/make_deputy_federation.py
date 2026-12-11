"""Build the Deputy Federation's national tree and mandate decisions."""
import argparse
import re
from collections import defaultdict
from pathlib import Path

import lore_data as L
from make_dmitrov import block, either, when
from make_regional_focuses import convoys, focus_text, write

P = "ktits_fdp_"
DOC = "Deputy-Federation-Focus-Tree.md"
BEGIN, END = "# BEGIN KTITS FDP FOCUSES", "# END KTITS FDP FOCUSES"
MANDATES, PAPERWORK = P + "mandates", P + "paperwork"
DOMESTIC = "has_country_leader_ideology = meritocracy"
CONTROL = "is_owned_and_controlled_by = ROOT is_core_of = ROOT"
PORT = CONTROL + " naval_base > 0"
COAST = CONTROL + " is_coastal = yes"


def negate(trigger):
    return block("NOT", trigger)


def focus_done(key):
    return f"has_completed_focus = {P + key}"


def threshold(var, amount):
    return block("check_variable", f"var = {var} value = {amount} compare = greater_than_or_equals")


def adjust(*, mandates=0, paperwork=0):
    effects = []
    for var, amount in ((MANDATES, mandates), (PAPERWORK, paperwork)):
        if amount:
            effects.append(block("add_to_variable", f"var = {var} value = {amount}"))
            effects.append(block("clamp_variable", f"var = {var} min = 0 max = 100"))
    if paperwork:
        effects.append(block("hidden_effect", f"{P}refresh = yes"))
    return " ".join(effects)


def experience(kind, amount):
    return f"{kind}_experience = {amount}"


def equipment(kind, amount):
    return block("add_equipment_to_stockpile", f"type = {kind} amount = {amount} producer = ROOT")


def research(key, category):
    return block("add_tech_bonus", f"name = {P + key} bonus = 0.5 uses = 1 category = {category}")


def construction(kind, amount=1, province=0):
    fields = f"type = {kind} level = {amount} instant_build = yes"
    if province:
        fields += f" province = {province}"
    slots = f"add_extra_state_shared_building_slots = {amount} " if kind in {"industrial_complex", "arms_factory", "dockyard"} else ""
    return slots + block("add_building_construction", fields)


def state_filter(ids):
    return either(*(f"state = {sid}" for sid in ids))


def infra_room():
    return "free_building_slots = { building = infrastructure size > 0 include_locked = no }"


def terrain_states(mod, states, owned):
    forests = set()
    for line in (mod / "map/definition.csv").read_text(encoding="utf-8-sig").splitlines():
        fields = line.split(";")
        if len(fields) > 6 and fields[0].isdigit() and fields[6] == "forest":
            forests.add(int(fields[0]))
    matches = sorted(sid for sid in owned if forests.intersection(states[sid]["provs"]))
    if not matches:
        raise ValueError("Deputy Federation has no forested starting state")
    return matches


def borders_for(pairs, states, owned, enemies):
    by_province = {province: sid for sid, state in states.items() for province in state["provs"]}
    frontiers = {tag: defaultdict(set) for tag in enemies}
    for left, right in pairs:
        for local, neighbor in ((left, right), (right, left)):
            sid, target = by_province.get(local), by_province.get(neighbor)
            if sid in owned and target is not None:
                tag = states[target]["owner"]
                if tag in frontiers:
                    frontiers[tag][sid].add(local)
    forts = {}
    for tag, positions in frontiers.items():
        chosen = [(sid, min(provinces)) for sid, provinces in sorted(positions.items())]
        if len(chosen) == 1:
            sid, first = chosen[0]
            options = positions[sid] - {first}
            if options:
                chosen.append((sid, min(options)))
        if len(chosen) < 2:
            raise ValueError(f"FDP has fewer than two border provinces against {tag}")
        forts[tag] = chosen[:2]
    return forts


def build(mod):
    mod = Path(mod)
    info = L.load_mod(mod)
    tags = {lore: tag for tag, lore in info["tag2lore"].items()}
    fdp, reich, soviet, aragon = (tags[key] for key in ("FDP", "TMR", "SVS", "Z06"))
    states = info["states"]
    owned = {sid for sid, state in states.items() if state["owner"] == fdp}
    capital = info["capital_state"]["FDP"]
    forests = terrain_states(mod, states, owned)
    forts = borders_for(L.province_adjacency(mod), states, owned, (reich, soviet))
    cabinet = f"original_tag = {fdp} {DOMESTIC}"
    own_capital = block(capital, CONTROL)
    held_capital = cabinet + " " + own_capital
    loc = {}
    focuses = []
    descriptions = focus_text(DOC)

    def focus(key, title, x, y, reward, parents=(), gate="", exclusive="", any_parent=False, icon="production", ai="factor = 12"):
        fid = P + key
        days, description = descriptions[title]
        loc[fid], loc[fid + "_desc"] = title, description
        fields = [f"id = {fid}", f"icon = GFX_goal_generic_{icon}", f"x = {x}", f"y = {y}",
                  f"cost = {days // 7}"]
        refs = [f"focus = {P + parent}" for parent in parents]
        if any_parent:
            fields.append(block("prerequisite", " ".join(refs)))
        else:
            fields.extend(block("prerequisite", ref) for ref in refs)
        if not parents:
            fields.append(block("allow_branch", f"original_tag = {fdp}"))
        if gate:
            fields += [block("available", gate), "cancel_if_invalid = yes", "continue_if_invalid = no"]
        if exclusive:
            fields.append(block("mutually_exclusive", f"focus = {P + exclusive}"))
        fields += [block("completion_reward", reward), block("ai_will_do", ai)]
        focuses.append("\tfocus = {\n\t\t" + "\n\t\t".join(fields) + "\n\t}")

    def line(x, y, parent, rows, icon="production"):
        for offset, (key, title, reward, gate) in enumerate(rows):
            focus(key, title, x, y + offset, reward, (parent,), gate, icon=icon)
            parent = key

    def rule_ai(option, other, weight):
        rule = P + "path"
        preference = (threshold(PAPERWORK, 60) if option == "rules" else negate(threshold(PAPERWORK, 60)))
        return (f"factor = {weight} modifier = {{ factor = 0 has_game_rule = {{ rule = {rule} option = {other} }} }} "
                f"modifier = {{ factor = 3 has_game_rule = {{ rule = {rule} option = {option} }} }} "
                f"modifier = {{ factor = 1.5 has_game_rule = {{ rule = {rule} option = default }} {preference} }}")

    focus("session", "Открыть сессию в Депутатске", 8, 0, "add_political_power = 50", gate=held_capital,
          icon="political_pressure", ai="factor = 1000")
    focus("districts", "Мандаты округов", 6, 1, adjust(mandates=12, paperwork=6), ("session",), held_capital,
          "rules", icon="political_pressure", ai=rule_ai("districts", "rules", 85))
    focus("rules", "Единый порядок заседаний", 10, 1, adjust(mandates=6, paperwork=-8), ("session",), held_capital,
          "districts", icon="political_pressure", ai=rule_ai("rules", "districts", 80))
    line(6, 2, "districts", (
        ("desks", "Приёмные на местах", adjust(mandates=8) + " add_stability = 0.03", held_capital),
        ("district_needs", "Ведомость нужд округов", "add_political_power = 25 " + adjust(mandates=6), held_capital),
        ("caucus", "Коалиция комиссий", adjust(mandates=15, paperwork=4) + " add_stability = 0.05", held_capital),
    ), "political_pressure")
    line(10, 2, "rules", (
        ("public_record", "Открытый регламент", adjust(paperwork=-10), held_capital),
        ("shared_books", "Общая книга ведомств", adjust(paperwork=-8) + " add_political_power = 25", held_capital),
        ("direct_vote", "Прямое голосование по смете", adjust(mandates=5, paperwork=-10) + " add_stability = 0.03", held_capital),
    ), "political_pressure")
    focus("budget", "Согласованный бюджет", 8, 5, adjust(mandates=-10) + " add_stability = 0.05 add_political_power = 50",
          ("caucus", "direct_vote"), held_capital + " " + threshold(MANDATES, 10), any_parent=True, icon="political_pressure")
    focus("emergency", "Аварийный протокол палат", 8, 6, adjust(paperwork=-6), ("budget",), held_capital, icon="political_pressure")

    focus("public_works", "Бюджет общественных работ", 23, 0, "add_political_power = 25")
    middle_capital = block(capital, f"{CONTROL} {infra_room()}")
    forest_site = f"{CONTROL} {state_filter(forests)} {infra_room()}"
    line(19, 1, "public_works", (
        ("bids", "Торги в Депутатске", block(capital, construction("industrial_complex")), own_capital),
        ("workshops", "Депутатские мастерские", block(capital, construction("industrial_complex")), own_capital),
        ("registry", "Единый реестр заказов", research("registry", "industry") + " " + adjust(paperwork=-4), ""),
        ("credit", "Кредиты обществам", adjust(mandates=-15) + " " + block(capital, construction("industrial_complex", 2)),
         held_capital + " " + threshold(MANDATES, 15)),
    ))
    line(23, 1, "public_works", (
        ("forest_roads", "Участки лесных дорог", block("random_owned_controlled_state", block("limit", forest_site) + " " + construction("infrastructure")),
         block("any_owned_state", forest_site)),
        ("depot", "Подъезды к депо", block(capital, construction("infrastructure")), middle_capital),
        ("repairs", "Запасные ремонтные бригады", equipment("motorized_equipment_1", 120) + f" add_ideas = {P}repairs_idea", ""),
    ))
    line(27, 1, "public_works", (
        ("coast_depot", "Склад у Синего моря", convoys(15), block("any_owned_state", PORT)),
        ("harbors", "Работы в гаванях", block("random_owned_controlled_state", block("limit", PORT) + " " + construction("dockyard")),
         block("any_owned_state", PORT)),
        ("sailings", "Учёт торговых рейсов", convoys(30) + " add_political_power = 25", block("any_owned_state", PORT)),
    ), "construct_naval_dockyard")

    focus("defense", "Смета пограничной обороны", 39, 0, experience("army", 15), icon="defence")
    for x, tag, branch, title, storage in (
        (34, reich, "reich", "Караулы у рейха", "Рубежные склады у рейха"),
        (38, soviet, "soviet", "Караулы у Союза", "Рубежные склады у Союза"),
    ):
        gate = either(*(block(sid, CONTROL) for sid, _ in forts[tag]))
        works = " ".join(block(sid, when(CONTROL, construction("bunker", province=province)))
                         for sid, province in forts[tag])
        focus(branch + "_guard", title, x, 1, works, ("defense",), gate, icon="defence")
        focus(branch + "_depot", storage, x, 2, equipment("support_equipment_1", 250) + " " + experience("army", 5),
              (branch + "_guard",), gate, icon="defence")
    focus("links", "Полевые связи округов", 36, 3, f"add_ideas = {P}links_idea",
          ("reich_depot", "soviet_depot"), icon="defence")
    line(42, 1, "defense", (
        ("material", "Материалы для гарнизонов", block(capital, construction("arms_factory")), own_capital),
        ("officers", "Школа окружных офицеров", experience("army", 10) + " " + research("officers", "infantry_weapons"), ""),
        ("main_reserve", "Резерв центрального штаба", adjust(mandates=-15) + " " + equipment("infantry_equipment_1", 800)
         + " add_war_support = 0.05", held_capital + " " + threshold(MANDATES, 15)),
    ), "defence")
    line(46, 1, "defense", (
        ("blue_watch", "Посты у Синего моря", experience("navy", 10) + " add_war_support = 0.03", block("any_owned_state", PORT)),
        ("squadron", "Дежурная эскадрилья", block("random_owned_controlled_state", block("limit", COAST) + " " + construction("air_base"))
         + " " + experience("air", 10), block("any_owned_state", COAST)),
    ), "defence")

    pacts = (("reich", reich, "Тямовский рейх"), ("soviet", soviet, "Советский Союз"), ("aragon", aragon, "Арагония"))
    focus("compacts", "Комиссия по внешним связям", 59, 0, "add_political_power = 25", icon="political_pressure")
    focus("independence", "Мандат на самостоятельность", 57, 1, adjust(mandates=-8) + " add_stability = 0.05",
          ("compacts",), f"{held_capital} is_subject = no {threshold(MANDATES, 8)}", icon="political_pressure")
    treaty_titles = (
        ("Нота в Барбинсберг", "Реестр приграничных поставок", "add_political_power = 50"),
        ("Нота в советскую столицу", "Торговые книги пограничья", "add_political_power = 30 " + equipment("motorized_equipment_1", 75)),
        ("Нота в Сарагосу-Калу", "Пропуска торговых обозов", "add_political_power = 35 " +
         block(capital, when(f"{CONTROL} {infra_room()}", construction("infrastructure")))),
    )
    for x, (key, tag, _), (letter, trade, reward) in zip((53, 57, 61), pacts, treaty_titles):
        line(x, 2, "independence", (
            (key + "_letter", letter, f"custom_effect_tooltip = {P + key}_open_tt", f"country_exists = {tag} is_subject = no"),
            (key + "_trade", trade, reward, f"is_subject = no has_non_aggression_pact_with = {tag}"),
        ), "political_pressure")
    arbitration = either(*(block("AND", f"{focus_done(key + '_trade')} has_non_aggression_pact_with = {tag}")
                           for key, tag, _ in pacts))
    focus("arbitration", "Пограничный арбитраж", 57, 4, "add_stability = 0.05 add_political_power = 40",
          tuple(key + "_trade" for key, _, _ in pacts), "is_subject = no " + arbitration, any_parent=True, icon="political_pressure")
    line(65, 1, "compacts", (
        ("surveyors", "Геодезисты рубежей", "add_political_power = 25 " + experience("army", 5), ""),
        ("district_census", "Перепись приграничных округов", adjust(mandates=5, paperwork=-5), held_capital),
    ), "political_pressure")

    generic = mod / "common/national_focus/generic.txt"
    original = generic.read_text(encoding="utf-8-sig")
    chunk = "\n".join((BEGIN, *focuses, END, ""))
    updated, count = re.subn(rf"(?ms)^{BEGIN}\n.*?^{END}\n", lambda _: chunk, original, count=1)
    if not count:
        end = original.rindex("}")
        updated = original[:end] + chunk + original[end:]
    if len(focuses) != len(descriptions) or len(focuses) != 44:
        raise ValueError(f"Expected 44 FDP national focuses; got {len(focuses)}")
    generic.write_text(updated, encoding="utf-8", newline="\n")
    mechanics(mod, loc, fdp, held_capital, pacts)
    print(f"Deputy Federation: 44 national focuses, two mandate measures, three treaty partners; capital {capital}")

def mechanics(mod, loc, fdp, held_capital, pacts):
    namespace = P + "events"
    category = P + "parliament"
    active = f"original_tag = {fdp} {DOMESTIC} {focus_done('session')}"
    effects = []
    levels = (
        ("low", negate(threshold(PAPERWORK, 40))),
        ("middle", f"{threshold(PAPERWORK, 40)} {negate(threshold(PAPERWORK, 70))}"),
        ("high", threshold(PAPERWORK, 70)),
    )
    for level, gate in levels:
        idea = P + level
        add = when(f"{DOMESTIC} {gate} {negate('has_idea = ' + idea)}", f"add_ideas = {idea}")
        remove = when(f"{negate(DOMESTIC)} has_idea = {idea}", f"remove_ideas = {idea}")
        replace = when(f"{DOMESTIC} {negate(block('AND', gate))} has_idea = {idea}", f"remove_ideas = {idea}")
        effects.extend((add, remove, replace))
    init = " ".join(
        when(negate(f"has_variable = {var}"), block("set_variable", f"var = {var} value = {value}"))
        for var, value in ((MANDATES, 35), (PAPERWORK, 55))
    )
    monthly = (
        when(held_capital,
             adjust(mandates=2)
             + " " + when(focus_done("emergency"), adjust(paperwork=-1))
             + " " + block("else_if", block("limit", negate(focus_done("public_record"))) + " " + adjust(paperwork=1)))
        + " " + block("else", adjust(mandates=-2))
    )
    debug = when("has_global_flag = ktits_debug",
                 f'log = "KTITS:SYS:[THIS.GetTag]:FDP_MONTH mandates=[?{MANDATES}] paperwork=[?{PAPERWORK}]"')
    write(mod, f"common/scripted_effects/{P}policy.txt",
          f"{P}initialize = {{ {init} }}\n{P}refresh = {{ " + " ".join(effects) + " }\n")
    opening = when(negate(f"has_country_flag = {P}opening_seen"), f"country_event = {{ id = {namespace}.1 }}")
    write(mod, f"common/on_actions/{P}policy.txt", f"""on_actions = {{
    on_startup = {{ effect = {{ {fdp} = {{ {P}initialize = yes {P}refresh = yes {opening} }} }} }}
    on_monthly = {{ effect = {{
        {when(f'tag = {fdp}', f'{P}initialize = yes {when(active, monthly)} {P}refresh = yes {debug}')}
    }} }}
}}
""")

    loc[category] = "Парламентские мандаты"
    loc[category + "_desc"] = ("Депутатск даёт +2 мандата в месяц, его утрата отнимает 2. "
                               "Согласования растут на 1 в месяц до открытого регламента. "
                               "При 40 и 70 пунктах меняется действие комиссий.")
    write(mod, f"common/decisions/categories/{P}policy.txt", f"""{category} = {{
    icon = generic_propaganda allowed = {{ original_tag = {fdp} }}
    scripted_gui = {P}policy_ui
    visible = {{ {DOMESTIC} }}
}}
""")
    decisions = []

    def decision(key, title, description, cost, gate, effect, days=0, ai="factor = 1", icon="generic_propaganda"):
        fid = P + key
        loc[fid], loc[fid + "_desc"] = title, description
        cooldown = f"{fid}_cooldown"
        if days:
            gate += f" NOT = {{ has_country_flag = {cooldown} }}"
            effect += f" set_country_flag = {{ flag = {cooldown} days = {days} }}"
        eligibility = f"{active} {gate}"
        decisions.append(f"""    {fid} = {{
        icon = {icon} cost = {cost}
        available = {{ {eligibility} }}
        complete_effect = {{ {when(eligibility, effect)} }}
        ai_will_do = {{ {ai} }}
    }}""")

    decision("hearing", "§OПолитика:§! Провести слушания", "Комиссии собирают подписи под согласованной повесткой.",
             25, held_capital + " " + negate(threshold(MANDATES, 93)), adjust(mandates=8, paperwork=4), 90,
             f"factor = 4 modifier = {{ factor = 0 {threshold(MANDATES, 50)} }}")
    decision("archive", "§OПолитика:§! Разобрать старые дела", "Секретари снимают с рассмотрения дублирующие постановления.",
             35, f"{held_capital} {threshold(MANDATES, 10)} {threshold(PAPERWORK, 12)}",
             adjust(mandates=-10, paperwork=-12), 120,
             f"factor = 5 modifier = {{ factor = 0 {negate(threshold(PAPERWORK, 65))} }}")
    decision("emergency_session", "§RАрмия:§! Созвать срочную сессию", "Депутаты снова садятся за стол после донесений с рубежа.",
             30, f"{held_capital} has_defensive_war = yes {negate(threshold(MANDATES, 89))}",
             adjust(mandates=12, paperwork=6), 120,
             f"factor = 12 modifier = {{ factor = 0 {threshold(MANDATES, 60)} }}")
    decision("estimate", "§GЭкономика:§! Утвердить смету", "Казначеи открывают финансирование очереди уже согласованных работ.",
             20, f"{held_capital} {focus_done('public_works')} {threshold(MANDATES, 18)}",
             adjust(mandates=-18) + f" add_timed_idea = {{ idea = {P}works_idea days = 90 }}", 120,
             f"factor = 5 modifier = {{ factor = 0 {negate(threshold(MANDATES, 42))} }}")

    event_rows = []

    def event(number, title, description, options, timeout=None, immediate=""):
        eid = f"{namespace}.{number}"
        loc[eid + ".t"], loc[eid + ".d"] = title, description
        fields = [f"id = {eid}", f"title = {eid}.t", f"desc = {eid}.d", "is_triggered_only = yes"]
        if timeout:
            fields.append(f"timeout_days = {timeout}")
        if immediate:
            fields.append(block("immediate", immediate))
        for index, (text_value, chance, effect) in enumerate(options):
            key = f"{eid}.{chr(97 + index)}"
            loc[key] = text_value
            fields.append(block("option", f"name = {key} ai_chance = {{ factor = {chance} }} {effect}"))
        event_rows.append("country_event = {\n    " + "\n    ".join(fields) + "\n}")

    event(1, "Первые подписи",
          "В Депутатске очередь в канцелярию длиннее очереди за хлебом. Один из десяти жителей вправе подписать постановление, зато каждому постановлению нужно ещё несколько подписей. Багаутдинов открывает заседание с двумя донесениями: на западе сверяют пограничные карты, на востоке считают наши станции. Пока комиссия спорит о повестке, путейцы просят разрешить ремонт.",
          (("Открыть заседание", 100, ""),), immediate=f"set_country_flag = {P}opening_seen")
    for number, (key, tag, title) in enumerate(pacts, 2):
        pending, retry = P + key + "_pending", P + key + "_retry"
        target_ready = block(tag, "is_subject = no")
        claims = block("any_owned_state", f"is_core_of = {fdp} is_claimed_by = {tag}")
        pledge = (
            f"is_subject = no country_exists = {tag} {target_ready} is_neighbor_of = {tag} "
            f"NOR = {{ has_war_with = {tag} has_non_aggression_pact_with = {tag} {claims} }}"
        )
        clear = f"clr_country_flag = {pending}"
        reply = block(fdp, f"has_country_flag = {pending} {active} {pledge}")
        loc[P + key + "_open_tt"] = f"Открывается решение о пакте. Адресат — {title}."
        decision(key + "_pact", f"§OПолитика:§! Предложить пакт. {title}",
                 "Посланники передают соседнему правительству пограничную ноту.", 35,
                 f"{focus_done(key + '_letter')} {pledge} NOR = {{ has_country_flag = {pending} has_country_flag = {retry} }}",
                 f"set_country_flag = {{ flag = {pending} days = 31 }} "
                 f"{tag} = {{ country_event = {{ id = {namespace}.{number} }} }}",
                 ai=f"factor = 2 modifier = {{ factor = 0 NOT = {{ has_opinion = {{ target = {tag} value > -20 }} }} }}")
        decline = when(block(fdp, f"has_country_flag = {pending}"),
                       block(fdp, f"{clear} set_country_flag = {{ flag = {retry} days = 180 }}"))
        accept = when(reply, f"diplomatic_relation = {{ country = {fdp} relation = non_aggression_pact }} {block(fdp, clear)}")
        accept += " " + block("else", decline)
        event(number, "Пограничная нота Депутатска",
              "Федерация предлагает закрепить мир на общей границе. Нота касается только действий двух правительств.",
              (("Отложить договор", 35, decline), ("Подписать пакт", 65, accept)), timeout=30)
    write(mod, f"common/decisions/{P}policy.txt", f"{category} = {{\n" + "\n".join(decisions) + "\n}\n")
    write(mod, f"events/{P}events.txt", f"add_namespace = {namespace}\n\n" + "\n\n".join(event_rows) + "\n")

    spirits = (
        ("low", "Работа по ведомости", "Секретари раскладывают документы по одному реестру.", "production_speed_industrial_complex_factor = 0.05"),
        ("middle", "Привычный порядок комиссий", "Обыватели знают, куда подать прошение и когда за ним прийти.", "stability_factor = 0.05 production_speed_buildings_factor = -0.05"),
        ("high", "Протоколы на протоколы", "Запрос успевает вернуться в исходную комиссию раньше, чем доходит до исполнителя.", "stability_factor = 0.05 production_speed_buildings_factor = -0.12 industrial_capacity_factory = -0.05"),
        ("repairs_idea", "Запасные ремонтные бригады", "Артели держат мастеров на нескольких запасных путях.", "repair_speed_factor = 0.05"),
        ("links_idea", "Полевые связи округов", "Участки фронта держат связь с ближними складами и друг с другом.", "army_defence_factor = 0.05 supply_consumption_factor = -0.05"),
        ("works_idea", "Согласованная смета работ", "Казначеи отпускают средства по подготовленной ведомости.", "production_speed_industrial_complex_factor = 0.10"),
    )
    rows = []
    for key, title, description, modifiers in spirits:
        fid = P + key
        loc[fid], loc[fid + "_desc"] = title, description
        rows.append(f"{fid} = {{ picture = generic_political_support allowed = {{ always = no }} modifier = {{ {modifiers} }} }}")
    write(mod, f"common/ideas/{P}spirits.txt", "ideas = { country = {\n" + "\n".join(rows) + "\n} }\n")
    loc[MANDATES], loc[PAPERWORK] = "Парламентские мандаты", "Нагрузка согласований"
    decision_bars(mod, loc)
    rule = P + "path"
    loc[rule] = "Парламентский путь Федерации"
    options = []
    for key, title, description in (
        ("default", "По умолчанию", "ИИ учитывает нагрузку согласований."),
        ("districts", "Мандаты округов", "ИИ укрепляет окружные комиссии."),
        ("rules", "Единый порядок", "ИИ сокращает цепочки согласований."),
    ):
        fid = rule + "_" + key
        loc[fid], loc[fid + "_desc"] = title, description
        options.append(f"option = {{ name = {key} text = {fid} desc = {fid}_desc {'default = yes' if key == 'default' else ''} }}")
    write(mod, f"common/game_rules/{P}path.txt", f"{rule} = {{ name = {rule} group = RULE_GROUP_AI_BEHAVIOR\n"
          + "\n".join(options) + "\n}\n")
    for language in ("russian", "english"):
        L.write_yml(mod / f"localisation/{language}/{P}l_{language}.yml", language,
                    [(key, value if language == "russian" else L.translit(value)) for key, value in loc.items()])


def decision_bars(mod, loc):
    """Reuse the alliance category's frame and segment sprites."""
    window = P + "policy_window"
    triggers, controls = [], []
    for key, title, var, y in (
        ("mandate_bar", "Мандаты", MANDATES, 2),
        ("paperwork_bar", "Согласования", PAPERWORK, 47),
    ):
        prefix = P + key
        loc[prefix + "_label"] = f"{title}: §Y[?{var}|0]§!/100"
        controls.append(f"""        instantTextBoxType = {{
            name = "{prefix}_text" position = {{ x = 14 y = {y} }}
            font = "hoi_16mbs" text = "{prefix}_label" format = left maxHeight = 18 maxwidth = 470
        }}
        iconType = {{
            name = "{prefix}_frame" spriteType = "GFX_ktits_ally_bar_frame" position = {{ x = 14 y = {y + 20} }}
        }}""")
        for segment in range(1, 21):
            name = f"{prefix}_{segment}"
            tier = 2 if key == "mandate_bar" else 1 if segment < 8 else 2 if segment < 14 else 4
            triggers.append(f"            {name}_visible = {{ {threshold(var, segment * 5)} }}")
            controls.append(f"""        iconType = {{
            name = "{name}" spriteType = "GFX_ktits_ally_seg_{tier}"
            position = {{ x = {17 + (segment - 1) * 23} y = {y + 23} }}
        }}""")
    write(mod, f"common/scripted_guis/{P}policy.txt",
          f"scripted_gui = {{\n    {P}policy_ui = {{\n        context_type = decision_category\n"
          f'        window_name = "{window}"\n        triggers = {{\n'
          + "\n".join(triggers) + "\n        }\n    }\n}\n")
    write(mod, f"interface/{P}policy.gui",
          f'guiTypes = {{\n    containerWindowType = {{\n        name = "{window}"\n'
          "        position = { x = 0 y = 0 }\n        size = { width = 100% height = 94 }\n        clipping = no\n"
          + "\n".join(controls) + "\n    }\n}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mod", type=Path, default=Path(L.DEFAULT_MOD))
    build(parser.parse_args().mod)
