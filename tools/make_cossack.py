"""Generate the Cossack Land's focus branches, internal balance and Soviet aid."""

import argparse
import re
from pathlib import Path

import lore_data as L
from make_regional_focuses import focus_text, write


P = "ktits_csk_"
BEGIN = "# BEGIN KTITS COSSACK FOCUSES"
END = "# END KTITS COSSACK FOCUSES"
TENSION = P + "clan_tension"
DOC = "Cossack-Land-Focus-Tree.md"
NATIVE = "is_owned_and_controlled_by = ROOT is_core_of = ROOT"


def block(key, body):
    return f"{key} = {{ {body} }}"


def limit(condition, effects):
    return block("if", f"{block('limit', condition)} {effects}")


def scoped_states(ids):
    return block("OR", " ".join(f"state = {sid}" for sid in ids))


def tension_at(amount, compare="greater_than_or_equals"):
    return block("check_variable", f"var = {TENSION} value = {amount} compare = {compare}")


def change_tension(amount):
    return (block("add_to_variable", f"var = {TENSION} value = {amount}")
            + f" {P}update_balance = yes")


def with_building_room(kind):
    return f"{NATIVE} free_building_slots = {{ building = {kind} size > 0 include_locked = no }}"


def construction(kind, *, slot=False, province=None):
    new_slot = "add_extra_state_shared_building_slots = 1 " if slot else ""
    location = f" province = {province}" if province else ""
    return new_slot + block("add_building_construction", f"type = {kind} level = 1 instant_build = yes{location}")


def controlled_build(conditions, kind, slot=False):
    return block("random_owned_controlled_state", f"{block('limit', conditions)} {construction(kind, slot=slot)}")


def research(key, category):
    return block("add_tech_bonus", f"name = {P}{key} bonus = 0.5 uses = 1 category = {category}")


def build(mod):
    mod = Path(mod)
    info = L.load_mod(mod)
    tags = {lore: tag for tag, lore in info["tag2lore"].items()}
    csk, dmk, sov = (tags[key] for key in ("KZZ", "DMK", "SVS"))
    states = info["states"]
    home_states = {sid for sid, state in states.items() if state["owner"] == csk}
    capital = info["capital_state"]["KZZ"]
    province_state = {p: sid for sid, state in states.items() for p in state["provs"]}
    centroids, _ = L.province_centroids(mod)
    borders = {}
    southern_neighbors = set()
    for pair in L.province_adjacency(mod):
        for local, neighbor in (pair, pair[::-1]):
            sid = province_state.get(local)
            other = province_state.get(neighbor)
            if sid not in home_states or other is None or other in home_states:
                continue
            owner = states[other]["owner"]
            if owner == dmk:
                borders[sid] = min(local, borders.get(sid, local))
            if owner != sov and centroids[neighbor][1] > centroids[local][1]:
                southern_neighbors.add(other)
    if not borders:
        raise ValueError("The exported map has no Cossack–Dmitrov land border")
    # The current owners can change during the campaign, so avoid baking in a tag list.
    south = "\n        ".join(
        block(sid, block("owner", f"NOT = {{ tag = {sov} }} is_neighbor_of = {csk} has_offensive_war_with = {csk}"))
        for sid in sorted(southern_neighbors)
    )
    defense = f"{P}southern_defense = yes"
    diplomatic = f"is_subject = no {dmk} = {{ is_subject = no }} country_exists = {dmk} is_neighbor_of = {dmk} NOT = {{ has_war_with = {dmk} }}"
    pact = f"{diplomatic} has_non_aggression_pact_with = {dmk}"
    eligible_soviet = f"country_exists = {sov} NOT = {{ has_war_with = {sov} }}"
    native_capital = block(capital, NATIVE)
    foothills = f"{with_building_room('infrastructure')} {scoped_states(sorted(borders))}"
    coast = f"{NATIVE} is_coastal = yes"
    port = f"{coast} naval_base > 0"
    steppe_states = sorted(home_states - set(borders))
    steppe = f"{NATIVE} {scoped_states(steppe_states)}" if steppe_states else NATIVE
    available_state = lambda cond: block("any_owned_state", cond)

    descriptions = focus_text(DOC)
    loc = {}
    focuses = []

    def focus(key, title, parent, x, y, reward, *, condition="", exclusive="", icon="political_pressure", ai="factor = 12"):
        fid = P + key
        days, desc = descriptions[title]
        loc[fid], loc[fid + "_desc"] = title, desc
        fields = [f"id = {fid}", f"icon = GFX_goal_generic_{icon}", f"x = {x}", f"y = {y}", f"cost = {days // 7}"]
        fields.append(block("prerequisite", f"focus = {P + parent}") if parent else block("allow_branch", f"original_tag = {csk}"))
        if condition:
            fields += [block("available", condition), "cancel_if_invalid = yes", "continue_if_invalid = no"]
        if exclusive:
            fields.append(block("mutually_exclusive", f"focus = {P + exclusive}"))
        fields += [block("completion_reward", reward), block("ai_will_do", ai)]
        focuses.append("\tfocus = {\n\t\t" + "\n\t\t".join(fields) + "\n\t}")

    def path_ai(path, other, peace, war):
        chosen = f"has_game_rule = {{ rule = {P}path option = {path} }}"
        opposite = f"has_game_rule = {{ rule = {P}path option = {other} }}"
        default = f"has_game_rule = {{ rule = {P}path option = default }}"
        return (f"factor = {peace} modifier = {{ factor = 0 {opposite} }} "
                f"modifier = {{ factor = {300 / peace:g} {chosen} }} "
                f"modifier = {{ factor = {war / peace:g} {defense} {default} }}")

    focus("circle", "Созвать станичный круг", None, 115, 3,
          f"add_political_power = 50 {P}init = yes", ai="factor = 1000")
    focus("compact", "Договор станиц", "circle", 104, 4,
          f"add_stability = 0.05 {change_tension(-10)}", exclusive="order", ai=path_ai("compact", "order", 80, 60))
    focus("charter", "Устав станичного круга", "compact", 104, 5, "add_political_power = 75")
    focus("commissions", "Выборные комиссии", "charter", 104, 6,
          f"add_stability = 0.05 {change_tension(-10)}", condition=tension_at(50, "less_than_or_equals"))
    focus("delegates", "Посланцы от станиц", "commissions", 104, 7,
          "add_political_power = 40 add_stability = 0.03")
    focus("order", "Единый приказ атамана", "circle", 108, 4, "add_war_support = 0.05 army_experience = 10",
          exclusive="compact", ai=path_ai("order", "compact", 60, 100))
    focus("defense_staff", "Штаб обороны", "order", 108, 5,
          f"army_experience = 15 add_timed_idea = {{ idea = {P}planning days = 365 }}", icon="defence")
    focus("supply_book", "Единая ведомость снабжения", "defense_staff", 108, 6,
          f"add_political_power = 50 add_timed_idea = {{ idea = {P}army_supply days = 365 }}")
    focus("winter_reserve", "Зимний запас застав", "supply_book", 108, 7,
          "add_equipment_to_stockpile = { type = support_equipment_1 amount = 200 producer = ROOT }")
    focus("contacts", "Связные в Ваньграде", "circle", 114, 4, "add_political_power = 25",
          condition=f"is_subject = no {eligible_soviet}", ai=f"factor = 25 modifier = {{ factor = 3 {defense} }}")
    supply = f"{P}station_supply = yes"
    focus("supply_route", "Маршрут станичных поставок", "contacts", 114, 5,
          f"{block(capital, construction('infrastructure'))} "
          f"{limit(f'{eligible_soviet} {sov} = {{ has_country_flag = ktits_sov_cossack_supply }}', supply)}",
          condition=block(capital, with_building_room("infrastructure")), icon="production")
    focus("pact", "Переговоры на перевалах", "circle", 120, 4,
          f"add_political_power = 25 {limit(f'NOT = {{ has_non_aggression_pact_with = {dmk} }}', f'{dmk} = {{ country_event = {{ id = {P}events.2 }} }}')}",
          condition=diplomatic)
    focus("border_commission", "Пограничная комиссия", "pact", 120, 5,
          f"add_stability = 0.05 {P}border_opinion = yes", condition=pact)
    focus("inventory", "Опись станичных запасов", None, 128, 3,
          block(capital, "add_extra_state_shared_building_slots = 1"), condition=native_capital, icon="production")
    focus("access_roads", "Подъездные пути", "inventory", 126, 4, controlled_build(foothills, "infrastructure"),
          condition=available_state(foothills), icon="production")
    pass_states = f"{NATIVE} {scoped_states(sorted(borders))}"
    focus("workshops", "Обозные мастерские", "access_roads", 126, 5, controlled_build(pass_states, "arms_factory", True),
          condition=available_state(pass_states), icon="production")
    focus("caspian_storage", "Каспийские склады", "inventory", 130, 4, controlled_build(coast, "industrial_complex", True),
          condition=available_state(coast), icon="production")
    focus("steppe_coops", "Степные кооперативы", "caspian_storage", 130, 5, controlled_build(steppe, "industrial_complex", True),
          condition=available_state(steppe), icon="production")
    focus("caspian_register", "Реестр каспийских перевозок", "steppe_coops", 130, 6,
          "add_equipment_to_stockpile = { type = convoy_1 amount = 15 producer = ROOT }",
          condition=available_state(port), icon="construct_naval_dockyard")
    focus("guards", "Наряды на перевалах", None, 138, 3, "army_experience = 15", icon="defence",
          ai=f"factor = 20 modifier = {{ factor = 3 {defense} }}")
    focus("mountaineers", "Горные учебные сотни", "guards", 136, 4, research("mountaineers", "mountaineers_tech"),
          icon="allies_build_infantry", ai=f"factor = 20 modifier = {{ factor = 3 {defense} }}")
    forts = " ".join(
        block(sid, limit(NATIVE, construction("bunker", province=province)))
        for sid, province in sorted(borders.items())[:2]
    )
    focus("telephones", "Связь застав", "mountaineers", 136, 5, forts,
          condition=available_state(pass_states), icon="defence")
    focus("training", "Общий сбор горных сотен", "telephones", 136, 6,
          "army_experience = 15 add_manpower = 1500", condition=available_state(pass_states), icon="defence")
    focus("patrol", "Прибрежный дозор", "guards", 140, 4, "navy_experience = 15",
          condition=available_state(port), icon="construct_naval_dockyard")
    focus("dockyard", "Мастерские у причала", "patrol", 140, 5, controlled_build(port, "dockyard", True),
          condition=available_state(port), icon="construct_naval_dockyard")
    focus("pilots", "Лоцманы Каспийской Дырки", "dockyard", 140, 6,
          f"navy_experience = 15 {research('pilots', 'mio_cat_tech_all_destroyer_and_modules')}",
          condition=available_state(port), icon="construct_naval_dockyard")

    tree = mod / "common/national_focus/generic.txt"
    source = tree.read_text(encoding="utf-8-sig")
    chunk = "\n".join((BEGIN, *focuses, END, ""))
    source, count = re.subn(rf"(?ms)^{BEGIN}\n.*?^{END}\n", lambda _: chunk, source)
    if not count:
        end = source.rindex("}")
        source = source[:end] + chunk + source[end:]
    tree.write_text(source, encoding="utf-8", newline="\n")

    build_mechanics(mod, csk, dmk, sov, south, diplomatic, loc)
    for language in ("russian", "english"):
        entries = [
            (key, (value if language == "russian" else L.translit(value)).replace("\n", r"\n"))
            for key, value in loc.items()
        ]
        L.write_yml(mod / f"localisation/{language}/{P}l_{language}.yml", language, entries)
    print(f"Cossack Land: {len(focuses)} focuses; capital {capital}, border forts {borders}, steppe {steppe_states}")


def build_mechanics(mod, csk, dmk, sov, south, diplomatic, loc):
    balance = P + "balance"
    response = P + "soviet_response"
    active = f"original_tag = {csk} has_completed_focus = {P}circle"
    aid_conditions = P + "can_receive_aid = yes"
    pending = P + "aid_pending"
    delivered = P + "aid_delivered"
    retry = P + "aid_retry"
    cooldown = f"set_country_flag = {{ flag = {retry} days = 180 }}"
    startup = P + "startup"
    namespace = P + "events"
    write(mod, f"common/scripted_triggers/{P}mechanics.txt", f"""
{P}southern_defense = {{
    has_defensive_war = yes
    OR = {{
        has_defensive_war_with = {dmk}
        {south}
    }}
}}
{P}can_receive_aid = {{
    is_subject = no
    {P}southern_defense = yes
    country_exists = {sov}
    NOT = {{ has_war_with = {sov} }}
    any_owned_state = {{ is_controlled_by = PREV }}
}}
""".lstrip())
    valid_request = f"has_country_flag = {pending} {aid_conditions}"
    unit = ('create_unit = { division = "name = \\"Добровольцы Союза\\" division_template = \\"Добровольцы Союза\\" '
            'start_experience_factor = 0.3 start_equipment_factor = 1" owner = PREV }')
    transfer = f"add_equipment_to_stockpile = {{ type = infantry_equipment amount = 2000 producer = {sov} }}"
    opinion = lambda tag: block("add_opinion_modifier", f"target = {tag} modifier = {P}border")
    write(mod, f"common/scripted_effects/{P}mechanics.txt", f"""
{P}init = {{
    if = {{
        limit = {{ NOT = {{ has_variable = {TENSION} }} }}
        set_variable = {{ var = {TENSION} value = 35 }}
    }}
}}
{P}update_balance = {{
    clamp_variable = {{ var = {TENSION} min = 0 max = 100 }}
    if = {{
        limit = {{ {tension_at(70)} NOT = {{ has_idea = {P}clan_divide }} }}
        add_ideas = {P}clan_divide
    }}
    else_if = {{
        limit = {{ {tension_at(60, 'less_than')} has_idea = {P}clan_divide }}
        remove_ideas = {P}clan_divide
    }}
}}
{P}deliver_aid = {{
    if = {{
        limit = {{ NOT = {{ has_country_flag = {delivered} }} }}
        set_country_flag = {delivered}
        clr_country_flag = {pending}
        {transfer}
        division_template = {{ name = "Добровольцы Союза"
            regiments = {{ infantry = {{ x = 0 y = 0 }} infantry = {{ x = 0 y = 1 }}
                           infantry = {{ x = 1 y = 0 }} infantry = {{ x = 1 y = 1 }} }}
        }}
        if = {{
            limit = {{ capital_scope = {{ is_owned_and_controlled_by = PREV }} }}
            capital_scope = {{ {unit} {unit} }}
        }}
        else = {{
            random_owned_controlled_state = {{ {unit} {unit} }}
        }}
    }}
}}
{P}refuse_aid = {{
    clr_country_flag = {pending}
    {cooldown}
    add_war_support = -0.03
    country_event = {{ id = {namespace}.4 }}
}}
{P}border_opinion = {{
    {opinion(dmk)}
    {dmk} = {{ {opinion(csk)} }}
}}
{P}station_supply = {{
    add_timed_idea = {{ idea = {P}trade_supply days = 180 }}
}}
""".lstrip())
    write(mod, f"common/on_actions/{P}mechanics.txt", f"""
on_actions = {{
    on_startup = {{ effect = {{
        {csk} = {{
            {P}init = yes
            if = {{
                limit = {{ NOT = {{ has_country_flag = {startup} }} }}
                set_country_flag = {startup}
                if = {{
                    limit = {{ {sov} = {{ has_completed_focus = ktits_sov_rc1 }} }}
                    set_country_flag = {delivered}
                }}
                country_event = {{ id = {namespace}.1 }}
            }}
        }}
    }} }}
    on_monthly = {{ effect = {{
        if = {{
            limit = {{ {active} }}
            {P}init = yes
            if = {{ limit = {{ has_defensive_war = yes }} {change_tension(2)} }}
            else_if = {{ limit = {{ has_war = no }} {change_tension(-1)} }}
        }}
    }} }}
    on_daily = {{ effect = {{
        if = {{
            limit = {{ tag = {csk} has_country_flag = {pending} NOT = {{ {aid_conditions} }} }}
            clr_country_flag = {pending}
            set_country_flag = {{ flag = {retry} days = 30 }}
        }}
    }} }}
}}
""".lstrip())
    categories = (
        (balance, f"original_tag = {csk}", active, "Внутренний баланс",
         f"Напряжённость между станицами: [?{TENSION}|0]/100. В месяц: +2 при обороне, −1 в мирное время. "
         "При 70 действует штраф стабильности, который снимается ниже 60.\n"
         "Станичный сход: 40 ПВ, −10 напряжённости. Ополчение: 50 ПВ, +3000 людских ресурсов, +8 напряжённости (+7 после Устава)."),
        (response, f"original_tag = {sov}", f"{csk} = {{ {valid_request} }}", "Запрос Казачьей Земли",
         "Станичные связные просят прислать оружие и две дивизии. На ответ отведено 30 дней."),
    )
    write(mod, f"common/decisions/categories/{P}mechanics.txt", "\n".join(
        f"{key} = {{ icon = generic_propaganda allowed = {{ {allowed} }} visible = {{ {visible} }} }}"
        for key, allowed, visible, _, _ in categories
    ) + "\n")
    for key, _, _, title, desc in categories:
        loc[key], loc[key + "_desc"] = title, desc
    decision_gates = {
        "gathering": f"{active} {tension_at(10)}",
        "militia": f"{active} {P}southern_defense = yes {tension_at(70, 'less_than_or_equals')}",
        "request": (f"{active} {aid_conditions} has_completed_focus = {P}contacts "
                    f"NOR = {{ has_country_flag = {pending} has_country_flag = {delivered} has_country_flag = {retry} }}"),
    }
    decisions = (
        ("gathering", "Станичный сход", "Старшие дворы собираются сверить спорные назначения и квоты.",
         40, 90, change_tension(-10), f"factor = 2 modifier = {{ factor = 4 {tension_at(65)} }}"),
        ("militia", "Созвать ополчение", "Станицы присылают людей на заставы по старшинству дворов.",
         50, 120, f"add_manpower = 3000 {limit(f'has_completed_focus = {P}charter', change_tension(7))} {block('else', change_tension(8))}",
         f"factor = 8 modifier = {{ factor = 0 {tension_at(62)} }}"),
        ("request", "Запрос помощи", "Связные передают в Ваньград ведомость недостающего оружия и просят прислать людей.",
         25, None,
         f"set_country_flag = {pending} country_event = {{ id = {namespace}.3 days = 30 }} "
         f"{sov} = {{ country_event = {{ id = {namespace}.6 }} }}",
         "factor = 25"),
    )
    entries = []
    for key, title, desc, cost, cooldown_days, effect, ai in decisions:
        fid = P + key
        loc[fid], loc[fid + "_desc"] = title, desc
        entry = [
            "icon = generic_propaganda", f"cost = {cost}",
            block("available", decision_gates[key]),
            block("complete_effect", limit(decision_gates[key], effect)),
            block("ai_will_do", ai),
        ]
        if cooldown_days:
            entry.insert(2, f"days_re_enable = {cooldown_days}")
        if key == "request":
            entry.insert(2, block("visible", f"has_completed_focus = {P}contacts NOT = {{ has_country_flag = {delivered} }}"))
        entries.append(block(fid, "\n        " + "\n        ".join(entry) + "\n    "))
    replies = []
    for key, title, desc, outcome, weight in (
        ("grant_aid", "Отправить станичную помощь", "Ваньградская комиссия готовит отправку оружия и добровольцев.",
         f"{P}deliver_aid = yes country_event = {{ id = {namespace}.5 }}", 20),
        ("deny_aid", "Оставить запрос без поддержки", "Комиссия отвечает, что груз не выделен.",
         f"{P}refuse_aid = yes", 5),
    ):
        fid = P + key
        loc[fid], loc[fid + "_desc"] = title, desc
        replies.append(f"""
    {fid} = {{
        icon = generic_propaganda
        available = {{ {csk} = {{ {valid_request} }} }}
        complete_effect = {{ {csk} = {{ {limit(valid_request, outcome)} }} }}
        ai_will_do = {{ factor = {weight} }}
    }}""")
    write(mod, f"common/decisions/{P}mechanics.txt",
          block(balance, "\n    " + "\n    ".join(entries) + "\n") + "\n"
          + block(response, "".join(replies) + "\n") + "\n")
    ideas = (
        ("clan_divide", "Раздор между станицами", "Старшие дворы задерживают общие списки и спорят о порядке караулов.", "stability_factor = -0.05"),
        ("planning", "Штаб обороны", "Связисты застав сверяют донесения на штабной карте.", "planning_speed = 0.05"),
        ("army_supply", "Единая ведомость снабжения", "Обозники кладут одну и ту же ведомость на столы разных застав.", "supply_consumption_factor = -0.05"),
        ("trade_supply", "Станичные поставки", "Связные Ваньграда передают грузы на подготовленных станциях.", "supply_consumption_factor = -0.05"),
    )
    for key, title, desc, _ in ideas:
        loc[P + key], loc[P + key + "_desc"] = title, desc
    write(mod, f"common/ideas/{P}mechanics.txt", "ideas = { country = {\n" + "\n".join(
        f"    {P}{key} = {{ picture = generic_political_support allowed = {{ always = no }} modifier = {{ {modifier} }} }}"
        for key, _, _, modifier in ideas
    ) + "\n} }\n")
    loc[P + "border"] = "Пограничная комиссия"
    write(mod, f"common/opinion_modifiers/{P}mechanics.txt",
          f"opinion_modifiers = {{ {P}border = {{ value = 20 months = 12 }} }}\n")
    options = [
        ("default", "По умолчанию", "ИИ выбирает путь по положению на границе."),
        ("compact", "Договор станиц", "ИИ укрепляет станичный круг."),
        ("order", "Единый приказ атамана", "ИИ укрепляет единое командование."),
    ]
    rules = []
    loc[P + "path"] = "Путь Казачьей Земли"
    for key, title, desc in options:
        loc[P + "path_" + key], loc[P + "path_" + key + "_desc"] = title, desc
        flag = " default = yes" if key == "default" else ""
        rules.append(f"    option = {{ name = {key} text = {P}path_{key} desc = {P}path_{key}_desc{flag} }}")
    write(mod, f"common/game_rules/{P}rules.txt",
          f"{P}path = {{\n    name = {P}path\n    group = RULE_GROUP_AI_BEHAVIOR\n" + "\n".join(rules) + "\n}\n")
    events = [f"add_namespace = {namespace}"]
    event_texts = (
        (1, "Круг в Дарьевской", "После отделения от Союза атаман Даша Юзеева созывает станичных делегатов. "
         "Из степей привозят подворные книги, с Куштуна — донесения застав. Прежде чем выбирать, чьим обещаниям верить, "
         "кругу предстоит договориться, кто отвечает за дорогу к перевалам.", "Открыть круг"),
        (4, "Ответа не будет", "В ведомости станичных связных против оружия и добровольцев оставлены пустые строки.", "Обойдёмся своими силами"),
        (5, "Помощь из Ваньграда", "На станцию прибыли ящики с винтовками и люди, согласившиеся остаться на заставе.", "Принять груз"),
        (6, "Запрос из Дарьевской", "Связные передали ведомость казачьих застав. Комиссии Ваньграда отвели тридцать дней на ответ в меню решений.", "К сведению"),
    )
    for number, title, desc, option in event_texts:
        eid = f"{namespace}.{number}"
        loc.update({eid + ".t": title, eid + ".d": desc, eid + ".a": option})
        events.append(f"""
country_event = {{
    id = {eid}
    is_triggered_only = yes
    title = {eid}.t
    desc = {eid}.d
    option = {{ name = {eid}.a }}
}}""")
    pact_event = f"{namespace}.2"
    loc.update({
        pact_event + ".t": "Парламентёры из Дарьевской",
        pact_event + ".d": "Казаки предлагают согласовать маршруты застав и подписать пакт, пока на перевалах стоят мирные караулы.",
        pact_event + ".a": "Согласиться",
        pact_event + ".b": "Отказать",
    })
    events.append(f"""
country_event = {{
    id = {pact_event}
    is_triggered_only = yes
    title = {pact_event}.t
    desc = {pact_event}.d
    option = {{ name = {pact_event}.b ai_chance = {{ factor = 20 }} }}
    option = {{
        name = {pact_event}.a
        ai_chance = {{ factor = 80 modifier = {{ factor = 0 has_completed_focus = ktits_dmk_passes }} }}
        {limit(f'{csk} = {{ {diplomatic} }}', f'diplomatic_relation = {{ country = {csk} relation = non_aggression_pact }}')}
    }}
}}

country_event = {{
    id = {namespace}.3
    is_triggered_only = yes
    hidden = yes
    immediate = {{
        if = {{ limit = {{ {valid_request} }} {P}refuse_aid = yes }}
    }}
}}
""")
    write(mod, f"events/{P}events.txt", "\n".join(events))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mod", type=Path, default=Path(L.DEFAULT_MOD))
    build(parser.parse_args().mod)
