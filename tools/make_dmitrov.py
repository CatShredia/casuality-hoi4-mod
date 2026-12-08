"""Build Dmitrov's internal and border focus branches and integration decisions."""

import argparse
import random
import re
from pathlib import Path

import lore_data as L
from make_regional_focuses import focus_text, write


P = "ktits_dmk_"
POINTS = P + "integration"
BEGIN = "# BEGIN KTITS DMITROV FOCUSES"
END = "# END KTITS DMITROV FOCUSES"
INDEPENDENT = "is_subject = no has_country_leader_ideology = integralism"
CONTROL = "is_owned_and_controlled_by = ROOT is_core_of = ROOT"


def block(key, body):
    return f"{key} = {{ {body} }}"


def either(*conditions):
    return block("OR", " ".join(conditions))


def when(condition, effect):
    return block("if", f"{block('limit', condition)} {effect}")


def points(amount):
    return (block("add_to_variable", f"var = {POINTS} value = {amount}")
            + " " + block("clamp_variable", f"var = {POINTS} min = 0 max = 100"))


def minimum(amount):
    return block("check_variable", f"var = {POINTS} value = {amount} compare = greater_than_or_equals")


def buildable(kind):
    return CONTROL + " " + block("free_building_slots", f"building = {kind} size > 0 include_locked = no")


def construct(kind):
    slot = "add_extra_state_shared_building_slots = 1 " if kind in {"industrial_complex", "arms_factory", "dockyard"} else ""
    return slot + block("add_building_construction", f"type = {kind} level = 1 instant_build = yes")


def research(name, category):
    return block("add_tech_bonus", f"name = {P + name} bonus = 0.5 uses = 1 category = {category}")


def build(mod):
    info = L.load_mod(mod)
    tags = {lore: tag for tag, lore in info["tag2lore"].items()}
    dmk, csk, srk, sov = (tags[key] for key in ("DMK", "KZZ", "SRK", "SVS"))
    states = info["states"]
    own = {sid for sid, state in states.items() if state["owner"] == dmk}
    city_names, _, _ = L.assign_state_names(info, "lore", random.Random(0))
    named = {city_names[sid]: sid for sid in own}
    capital, shir, kyz = (named[city] for city in ("Ордабад", "Ширкент", "Кзыл-Шахр"))
    home = " ".join(block(sid, CONTROL) for sid in (capital, shir, kyz))
    province_states = {prov: sid for sid, state in states.items() for prov in state["provs"]}
    border = {}
    claims = set()
    for pair in L.province_adjacency(mod):
        for province, other in (pair, pair[::-1]):
            sid = province_states.get(province)
            neighbor = province_states.get(other)
            if sid in own and neighbor is not None and states[neighbor]["owner"] == csk:
                border[sid] = min(province, border.get(sid, province))
                claims.add(neighbor)
    if not border:
        raise ValueError("Dmitrov and Cossack Land have no shared boundary on the exported map")
    claims = sorted(claims)[:5]
    border_states = sorted(border)
    own_condition = either(*(block(sid, CONTROL) for sid in border_states))
    csk_claim_condition = either(*(block(sid, f"is_owned_by = {csk} is_claimed_by = {dmk}") for sid in claims))
    csk_owner_condition = either(*(block(sid, f"is_owned_by = {csk}") for sid in claims))
    sov_claim_condition = either(f"has_war_with = {sov}", block("any_owned_state", f"is_claimed_by = {sov}"))

    def building_effect(sid, kind, condition=CONTROL):
        return block(sid, when(condition, construct(kind)))

    port = CONTROL + " naval_base > 0"
    coast = CONTROL + " is_coastal = yes"
    # The canon locates the Shirchay in the south. The export has no river-to-state lookup.
    # Use the southernmost native states as the eligible road-building area.
    centroids, _ = L.province_centroids(mod)
    southern = sorted(own, key=lambda sid: (-sum(centroids[p][1] for p in states[sid]["provs"])
                                           / len(states[sid]["provs"]), sid))[:4]

    def listed(ids):
        return either(*(f"state = {sid}" for sid in ids))

    def any_state(condition):
        return block("any_owned_state", condition)

    def random_build(condition, kind):
        return block("random_owned_controlled_state", f"{block('limit', condition)} {construct(kind)}")

    def peace(target):
        return (f"country_exists = {target} is_neighbor_of = {target} "
                f"{block(target, 'is_subject = no')} NOT = {{ has_war_with = {target} }}")

    csk_peace = f"{INDEPENDENT} {peace(csk)}"
    csk_trade = f"{csk_peace} has_non_aggression_pact_with = {csk}"
    csk_dispute = (f"{csk_peace} NOT = {{ has_non_aggression_pact_with = {csk} "
                   f"has_truce_with = {csk} is_in_faction_with = {csk} has_wargoal_against = {csk} }}")
    srk_peace = f"{INDEPENDENT} {peace(srk)}"
    loc = {}
    focuses = []
    doc = focus_text("Dmitrov-Principality-Focus-Tree.md")

    def focus(key, title, parent, x, y, reward, *, condition="", exclusive="", icon="political_pressure", ai="factor = 12"):
        fid = P + key
        days, desc = doc[title]
        loc[fid], loc[fid + "_desc"] = title, desc
        fields = [f"id = {fid}", f"icon = GFX_goal_generic_{icon}", f"x = {x}", f"y = {y}",
                  f"cost = {days // 7}"]
        fields.append(block("prerequisite", f"focus = {P + parent}") if parent
                      else block("allow_branch", f"original_tag = {dmk}"))
        if condition:
            fields += [block("available", condition), "cancel_if_invalid = yes", "continue_if_invalid = no"]
        if exclusive:
            fields.append(block("mutually_exclusive", f"focus = {P + exclusive}"))
        fields += [block("completion_reward", reward), block("ai_will_do", ai)]
        focuses.append("\tfocus = {\n\t\t" + "\n\t\t".join(fields) + "\n\t}")

    def path_ai(path, other, weight):
        rule = P + "path"
        gate = lambda option: block("has_game_rule", f"rule = {rule} option = {option}")
        return f"factor = {weight} modifier = {{ factor = 0 {gate(other)} }} modifier = {{ factor = {300 / weight:g} {gate(path)} }}"

    focus("register", "Собрать ведомости княжества", None, 117, 7,
          f"add_political_power = 50 {P}init = yes", condition=INDEPENDENT, ai="factor = 1000")
    focus("agreements", "Провинциальные соглашения", "register", 112, 8, f"add_stability = 0.05 {points(10)}",
          condition=INDEPENDENT, exclusive="order", ai=path_ai("agreements", "order", 80))
    focus("tax", "Совместные налоговые палаты", "agreements", 112, 9, "add_political_power = 75",
          condition=INDEPENDENT)
    focus("charter", "Согласованный устав округов", "tax", 112, 10, random_build(CONTROL, "industrial_complex"),
          condition=f"{INDEPENDENT} {minimum(40)} {any_state(CONTROL)}")
    focus("commissions", "Окружные комиссии", "charter", 112, 11, f"add_stability = 0.03 {points(8)}",
          condition=INDEPENDENT)
    focus("order", "Единый порядок", "register", 122, 8, f"add_war_support = 0.05 {points(10)}",
          condition=INDEPENDENT, exclusive="agreements", ai=path_ai("order", "agreements", 60))
    focus("inspectors", "Школа княжеских инспекторов", "order", 122, 9, "add_political_power = 50",
          condition=INDEPENDENT)
    focus("staff", "Общие окружные штабы", "inspectors", 122, 10,
          f"army_experience = 15 add_timed_idea = {{ idea = {P}staff_idea days = 365 }}",
          condition=f"{INDEPENDENT} {minimum(40)}")
    rifles = "add_equipment_to_stockpile = { type = infantry_equipment_1 amount = 1000 producer = ROOT }"
    focus("mobilization", "Окружные списки резерва", "staff", 122, 11, f"{rifles} {points(8)}",
          condition=INDEPENDENT)

    def event_request(id_, target):
        return block(target, block("country_event", f"id = {P}diplomacy.{id_}"))

    def opinion(target, key):
        return (block("add_opinion_modifier", f"target = {target} modifier = {P + key}") + " "
                + block(target, block("add_opinion_modifier", f"target = {dmk} modifier = {P + key}")))

    focus("talks", "Переговоры со станицами", "agreements", 110, 9,
          "add_political_power = 25 " + when(f"has_non_aggression_pact_with = {csk}", opinion(csk, "pact"))
          + " " + block("else", event_request(1, csk)), condition=csk_peace, exclusive="passes")
    focus("wagons", "Пропуск торговых обозов", "talks", 110, 10,
          event_request(2, csk), condition=csk_trade)
    focus("watch", "Слежение за границей СССР", "register", 115, 8,
          "add_war_support = 0.05 army_experience = 10", condition=f"{INDEPENDENT} {sov_claim_condition}", ai="factor = 45")
    forts = []
    for sid in border_states[:2]:
        building = block("add_building_construction", f"type = bunker level = 1 instant_build = yes province = {border[sid]}")
        forts.append(block(sid, when(CONTROL, building)))
    focus("reserves", "Переставить окружные резервы", "watch", 115, 9,
          "army_experience = 10 " + " ".join(forts),
          condition=f"{INDEPENDENT} {either(*(block(sid, CONTROL) for sid in border_states[:2]))}", ai="factor = 45")
    focus("caravans", "Соглашение о караванах", "register", 118, 8,
          "add_political_power = 25 " + event_request(3, srk), condition=srk_peace)
    claim_effect = " ".join(block(sid, when(f"is_owned_by = {csk}", "add_claim_by = ROOT")) for sid in claims)
    war_ai = f"factor = 30 modifier = {{ factor = 0 OR = {{ has_war = yes NOT = {{ strength_ratio = {{ tag = {csk} ratio > 1 }} }} }} }}"
    focus("passes", "Претензии на перевалы", "order", 124, 9, f"add_war_support = 0.05 {claim_effect}",
          condition=f"{csk_dispute} {csk_owner_condition}", exclusive="talks", ai=war_ai)
    focus("note", "Нота в Дарьевскую", "passes", 124, 10,
          "add_political_power = 25 " + event_request(4, csk), condition=f"{csk_dispute} {csk_claim_condition}", ai=war_ai)

    focus("markets", "Опись рынков Ордабада", None, 131, 7,
          "add_political_power = 25 " + block(capital, when(CONTROL, "add_extra_state_shared_building_slots = 1")),
          condition=block(capital, CONTROL), icon="production")
    focus("approaches", "Подъезды к Ширкенту", "markets", 130, 8, building_effect(shir, "infrastructure", buildable("infrastructure")),
          condition=block(shir, buildable("infrastructure")), icon="production")
    focus("workshops", "Мастерские Кзыл-Шахра", "approaches", 130, 9, building_effect(kyz, "arms_factory"),
          condition=block(kyz, CONTROL), icon="production")
    focus("orders", "Артиллерийские заказы Кзыл-Шахра", "workshops", 130, 10, research("orders", "artillery"),
          condition=block(kyz, CONTROL), icon="production")
    river = f"{buildable('infrastructure')} {listed(southern)}"
    focus("roads", "Дороги вдоль Ширчая", "markets", 132, 8, random_build(river, "infrastructure"),
          condition=any_state(river), icon="production")
    focus("customs", "Таможенные склады у пролива", "roads", 132, 9, random_build(port, "industrial_complex"),
          condition=any_state(port), icon="production")
    convoys = "add_equipment_to_stockpile = { type = convoy_1 amount = 20 producer = ROOT }"
    focus("registry", "Реестр торговых судов", "customs", 132, 10,
          "add_political_power = 25 " + convoys, condition=any_state(port), icon="production")
    focus("review", "Смотр княжеских частей", None, 139, 7, "army_experience = 15", icon="allies_build_infantry")
    focus("drills", "Перевальные учения", "review", 137, 8, research("drills", "mountaineers_tech"),
          icon="allies_build_infantry")
    mountain_road = f"{buildable('infrastructure')} {listed(border_states)}"
    focus("mountain_road", "Ремонт горных дорог", "drills", 137, 9,
          "army_experience = 10 " + random_build(mountain_road, "infrastructure"),
          condition=any_state(mountain_road), icon="production")
    support = "add_equipment_to_stockpile = { type = support_equipment_1 amount = 250 producer = ROOT }"
    focus("signals", "Сигнальные посты Куштуна", "mountain_road", 137, 10, "army_experience = 10 " + support,
          condition=own_condition, icon="defence")
    focus("pilots", "Лоцманы пролива", "review", 139, 8, "navy_experience = 15", condition=any_state(port), icon="construct_naval_dockyard")
    focus("slipway", "Стапель для сторожевых судов", "pilots", 139, 9,
          random_build(port, "dockyard") + " " + research("slipway", "mio_cat_tech_all_destroyer_and_modules"),
          condition=any_state(port), icon="construct_naval_dockyard")
    airfields = f"{coast} free_building_slots = {{ building = air_base size > 0 include_locked = no }}"
    focus("lookouts", "Наблюдатели над проливом", "review", 141, 8,
          "air_experience = 10 " + random_build(airfields, "air_base"),
          condition=any_state(airfields), icon="defence")
    focus("interceptors", "Дежурные звенья пролива", "lookouts", 141, 9,
          "air_experience = 10 " + research("interceptors", "light_fighter"),
          condition=any_state(coast), icon="defence")

    tree = mod / "common/national_focus/generic.txt"
    original = tree.read_text(encoding="utf-8-sig")
    chunk = "\n".join((BEGIN, *focuses, END, ""))
    updated, count = re.subn(rf"(?ms)^{BEGIN}\n.*?^{END}\n", lambda _: chunk, original, count=1)
    if not count:
        end = original.rindex("}")
        updated = original[:end] + chunk + original[end:]
    tree.write_text(updated, encoding="utf-8", newline="\n")

    write(mod, f"common/scripted_effects/{P}integration.txt", f"""{P}init = {{
    if = {{
        limit = {{ NOT = {{ has_variable = {POINTS} }} }}
        set_variable = {{ var = {POINTS} value = 25 }}
    }}
}}
""")
    active = f"original_tag = {dmk} {INDEPENDENT} has_completed_focus = {P}register"
    write(mod, f"common/on_actions/{P}integration.txt", f"""on_actions = {{
    on_startup = {{ effect = {{ {dmk} = {{ {P}init = yes }} }} }}
    on_monthly = {{ effect = {{ if = {{ limit = {{ {active} }} {P}init = yes
        if = {{ limit = {{ {home} }} {points(2)} }}
    }} }} }}
}}
""")
    loc[POINTS] = "Очки интеграции"
    loc[POINTS + "_desc"] = ("Ордабад ведёт общую книгу округов.\n"
                            f"Запас: [?{POINTS}|0]/100. Ежемесячный прирост: +2 при владении и контроле Ордабада, Ширкента и Кзыл-Шахра.\n"
                            "Окружные училища и склады стоят по 35 ПВ и 25 очков. Налоговые палаты снижают цену училищ, а школа инспекторов — цену складов до 20 очков.")
    write(mod, f"common/decisions/categories/{P}integration.txt",
          f"{POINTS} = {{ icon = generic_propaganda allowed = {{ original_tag = {dmk} }} visible = {{ {active} }} }}\n")
    decisions = []
    for key, title, desc, discount, effect in (
        ("schools", "Окружные училища", "Училища открывают набор по спискам окружных комиссий.",
         "tax", "add_to_variable = { var = ktits_spec_own value = 3 } ktits_education_update = yes"),
        ("depots", "Окружные склады", "Хранители сводят запасы муки и фуража в книги, доступные штабам.",
         "inspectors", f"add_timed_idea = {{ idea = {P}depots_idea days = 120 }}"),
    ):
        for amount, discounted in ((25, False), (20, True)):
            fid = P + key + ("_discount" if discounted else "")
            loc[fid], loc[fid + "_desc"] = title, f"{desc} Расход: {amount} очков интеграции."
            has_discount = f"has_completed_focus = {P + discount}"
            visible = has_discount if discounted else block("NOT", has_discount)
            gate = f"{active} {visible} {minimum(amount)} NOT = {{ has_country_flag = {P + key}_cooldown }}"
            decisions.append(f"""    {fid} = {{
        icon = generic_propaganda
        cost = 35
        days_re_enable = 180
        visible = {{ {visible} }}
        available = {{ {gate} }}
        complete_effect = {{ if = {{ limit = {{ {gate} }}
            {points(-amount)}
            set_country_flag = {{ flag = {P + key}_cooldown days = 180 }}
            {effect}
        }} }}
        ai_will_do = {{ factor = 1 modifier = {{ factor = 0 NOT = {{ {minimum(amount + 40)} }} }} }}
    }}""")
    write(mod, f"common/decisions/{P}integration.txt", f"{POINTS} = {{\n" + "\n".join(decisions) + "\n}\n")
    spirits = []
    for key, title, desc, modifier in (
        ("staff_idea", "Общие окружные штабы", "Округа сверяют карты и списки обозов перед выдвижением частей.", "planning_speed = 0.05"),
        ("depots_idea", "Окружные склады", "Командиры берут припасы по окружным ведомостям и реже ждут обозов из столицы.", "supply_consumption_factor = -0.05"),
    ):
        loc[P + key], loc[P + key + "_desc"] = title, desc
        spirits.append(f"{P + key} = {{ picture = generic_political_support allowed = {{ always = no }} modifier = {{ {modifier} }} }}")
    write(mod, f"common/ideas/{P}integration.txt", "ideas = { country = {\n" + "\n".join(spirits) + "\n} }\n")
    write(mod, f"common/opinion_modifiers/{P}diplomacy.txt", f"""opinion_modifiers = {{
    {P}pact = {{ value = 15 months = 12 }}
    {P}trade = {{ value = 20 months = 12 }}
}}
""")
    loc.update({P + "pact": "Переговоры со станицами", P + "trade": "Караванный протокол"})
    claim_list = " ".join(map(str, claims))
    war_goal = block("create_wargoal", f"type = take_claimed_state target = {csk} generator = {{ {claim_list} }}")
    events = []
    for number, gate, title, desc, accept, decline in (
        (1, csk_peace, "Посланники из Ордабада", "Княжеские посланники предлагают договориться о маршрутах пограничных караулов и подписать пакт.",
         f"diplomatic_relation = {{ country = {dmk} relation = non_aggression_pact }} {block(dmk, opinion(csk, 'pact'))}", ""),
        (2, csk_trade, "Пропуск торговых обозов", "Караванщики привезли проект общих пропусков для проезда через перевалы.",
         f"add_political_power = 25 {block(dmk, 'add_political_power = 25 ' + opinion(csk, 'trade'))}", ""),
        (3, srk_peace, "Протокол о караванах", "Ордабадские купцы предлагают согласовать порядок осмотра караванов у границы.",
         block(dmk, opinion(srk, "trade")), ""),
        (4, f"{csk_dispute} {csk_claim_condition}", "Нота в Дарьевскую", "Ордабад требует встречи по спорным участкам перевальных дорог.",
         block(dmk, f"set_country_flag = {{ flag = {P}negotiating days = 180 }}"), block(dmk, war_goal)),
    ):
        eid = f"{P}diplomacy.{number}"
        loc.update({eid + ".t": title, eid + ".d": desc, eid + ".a": "Согласиться", eid + ".b": "Отказать"})
        # Explicit country scopes make the same eligibility check reusable at click and at reply.
        guarded = f"country_exists = {dmk} {block(dmk, gate)}"
        events.append(f"""country_event = {{
    id = {eid}
    title = {eid}.t
    desc = {eid}.d
    is_triggered_only = yes
    option = {{ name = {eid}.a ai_chance = {{ factor = {30 if number == 4 else 80} }}
        {when(guarded, accept)}
    }}
    option = {{ name = {eid}.b ai_chance = {{ factor = {70 if number == 4 else 20} }}
        {when(guarded, decline) if decline else ""}
    }}
}}""")
    write(mod, f"events/{P}diplomacy.txt", f"add_namespace = {P}diplomacy\n\n" + "\n\n".join(events) + "\n")
    rule = P + "path"
    loc[rule] = "Путь Дмитровского княжества"
    options = []
    for key, title, desc in (
        ("default", "По умолчанию", "ИИ выбирает путь по обычным приоритетам."),
        ("agreements", "Провинциальные соглашения", "ИИ договаривается с округами и соседями княжества."),
        ("order", "Единый порядок", "ИИ укрепляет окружные штабы и добивается пересмотра границ."),
    ):
        loc[f"{rule}_{key}"], loc[f"{rule}_{key}_desc"] = title, desc
        options.append(f"""    option = {{
        name = {key}
        text = {rule}_{key}
        desc = {rule}_{key}_desc
        {"default = yes" if key == "default" else ""}
    }}""")
    write(mod, f"common/game_rules/{P}paths.txt",
          f"{rule} = {{\n    name = {rule}\n    group = RULE_GROUP_AI_BEHAVIOR\n" + "\n".join(options) + "\n}\n")
    for lang in ("russian", "english"):
        entries = [(key, value.replace("\n", r"\n") if lang == "russian" else L.translit(value).replace("\n", r"\n"))
                   for key, value in loc.items()]
        L.write_yml(mod / f"localisation/{lang}/{P}l_{lang}.yml", lang, entries)
    print(f"Dmitrov: {len(focuses)} focuses; cities {capital}/{shir}/{kyz}, border {border_states}, claims {claims}, southern roads {southern}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mod", type=Path, default=Path(L.DEFAULT_MOD))
    build(parser.parse_args().mod)
