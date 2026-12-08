"""Build the Federation's national branches and port-dependent Grass trade."""
import argparse
import random
import re
from pathlib import Path

import lore_data as L
from make_dmitrov import block, either, when
from make_regional_focuses import convoys, focus_text, write

P = "ktits_trv_"
G = "ktits_regional_trv_"
STOCK = P + "grass_stock"
DOC = "Travinnaya-Federation-Focus-Tree.md"
BEGIN, END = "# BEGIN KTITS TRAVINNAYA FOCUSES", "# END KTITS TRAVINNAYA FOCUSES"
CONTROL = "is_owned_and_controlled_by = ROOT is_core_of = ROOT"


def stock(amount):
    return (block("add_to_variable", f"var = {STOCK} value = {amount}")
            + " " + block("clamp_variable", f"var = {STOCK} min = 0 max = 100"))


def minimum(amount):
    return block("check_variable", f"var = {STOCK} value = {amount} compare = greater_than_or_equals")


def build(mod):
    mod = Path(mod)
    info = L.load_mod(mod)
    tags = {lore: tag for tag, lore in info["tag2lore"].items()}
    trv = tags["TRV"]
    names, _, _ = L.assign_state_names(info, "lore", random.Random(0))
    native = {names[sid]: sid for sid, state in info["states"].items() if state["owner"] == trv}
    port_ids = tuple(native[name] for name in ("Травопорт", "Пыхалово", "Бонгкок"))
    capital, middle, east = port_ids

    def state(sid, condition=CONTROL):
        return block(sid, condition)

    def port(sid):
        return state(sid, CONTROL + " naval_base > 0")

    def building(sid, kind, amount=1):
        site = CONTROL
        if kind in {"dockyard", "naval_base", "coastal_bunker"}:
            site += " naval_base > 0"
        if kind == "infrastructure":
            site += " " + block("free_building_slots", f"building = {kind} size > 0 include_locked = no")
        award = ""
        if kind in {"industrial_complex", "dockyard"}:
            award = f"add_extra_state_shared_building_slots = {amount} "
        award += block("add_building_construction", f"type = {kind} level = {amount} instant_build = yes"
                       + (" province = { limit_to_naval_base = yes }" if kind in {"naval_base", "coastal_bunker"} else ""))
        return block(sid, when(site, award))

    def equipment(kind, amount):
        return block("add_equipment_to_stockpile", f"type = {kind} amount = {amount} producer = ROOT")

    exchange = f"has_completed_focus = {P}exchange"
    trade = (f"is_subject = no has_completed_focus = {G}exports {port(capital)} "
             + either(port(middle), port(east)) + " "
             + either("has_equipment = { convoy > 59 }",
                      block("AND", f"{exchange} has_equipment = {{ convoy > 39 }}")))
    operational = P + "export_operational = yes"
    write(mod, f"common/scripted_triggers/{P}trade.txt", f"{P}export_operational = {{ {trade} }}\n")

    loc = {}
    rows = []
    descriptions = focus_text(DOC)

    def focus(key, title, x, y, parent, reward, gate="", exclusive=None, icon="production"):
        fid = P + key
        days, desc = descriptions[title]
        loc[fid], loc[fid + "_desc"] = title, desc
        if isinstance(parent, str):
            parent = (parent,)
        parents = " ".join("focus = " + (item if item.startswith(G) else P + item) for item in parent)
        fields = [f"id = {fid}", f"icon = GFX_goal_generic_{icon}", f"x = {x}", f"y = {y}",
                  f"cost = {days // 7}", block("prerequisite", parents)]
        if exclusive:
            fields.append(block("mutually_exclusive", f"focus = {P + exclusive}"))
        if gate:
            fields += [block("available", gate), "cancel_if_invalid = yes", "continue_if_invalid = no"]
        fields += [block("completion_reward", reward), block("ai_will_do", "factor = 12")]
        rows.append("\tfocus = {\n\t\t" + "\n\t\t".join(fields) + "\n\t}")

    focus("charter", "Устав Совета", 116, 8, G + "council", "add_political_power = 50", "is_subject = no")
    focus("islands", "Полномочия островов", 114, 9, "charter", "add_stability = 0.03", exclusive="authority")
    focus("markets", "Местные рынки", 114, 10, "islands", stock(10))
    focus("warehouses", "Распределённые склады", 114, 11, "markets",
          building(middle, "industrial_complex") + " " + building(east, "industrial_complex"), port(middle) + " " + port(east))
    focus("budgets", "Согласование бюджетов", 114, 12, "warehouses", f"add_political_power = 50 add_ideas = {P}local_budgets")
    focus("authority", "Единая портовая служба", 118, 9, "charter", "add_political_power = 40", exclusive="islands")
    focus("fees", "Общие портовые сборы", 118, 10, "authority", stock(5) + " add_political_power = 35")
    focus("reserve", "Федеральный резерв", 118, 11, "fees", building(capital, "industrial_complex", 2), port(capital))
    focus("supply", "Единые правила снабжения", 118, 12, "reserve", f"add_ideas = {P}central_supply")

    focus("harvest", "Реестр урожая", 128, 11, G + "exports", stock(10), port(capital))
    focus("standards", "Нормы хранения", 124, 12, "harvest", stock(10))
    focus("exchange", "Морская биржа Травопорта", 124, 13, "standards", "add_political_power = 20", port(capital))
    focus("trade_fund", "Фонд островной торговли", 124, 14, "exchange",
          building(capital, "industrial_complex") + " add_political_power = 35", operational)
    focus("brit_market", "Бриттанские торговые дома", 128, 12, "harvest", f"country_event = {{ id = {P}events.1 }}")
    focus("soy_market", "Соевые оптовики", 132, 12, "harvest", f"country_event = {{ id = {P}events.1 }}")
    focus("orders", "Долгосрочные заказы", 130, 14, ("brit_market", "soy_market"), convoys(25) + " " + stock(10),
          either(f"has_country_flag = {P}brit_contract", f"has_country_flag = {P}soy_contract"))

    focus("routes", "Федеральная карта переправ", 142, 9, G + "routes", "navy_experience = 15")
    focus("capital_roads", "Подъезды Травопорта", 138, 10, "routes", building(capital, "infrastructure"), port(capital))
    focus("middle_port", "Углубить причалы Пыхалова", 142, 10, "routes", building(middle, "naval_base"), port(middle))
    focus("middle_docks", "Мастерские Расслабона", 142, 11, "middle_port", building(middle, "dockyard"), port(middle))
    focus("east_port", "Причалы Бонгкока", 146, 10, "routes", building(east, "naval_base"), port(east))
    focus("east_stores", "Запасные склады Лени", 146, 11, "east_port",
          building(east, "industrial_complex") + " " + stock(5), port(east))
    focus("dispatch", "Диспетчеры проливов", 142, 12, ("capital_roads", "middle_docks", "east_stores"),
          convoys(30) + " add_stability = 0.03")

    focus("guard", "Устав островного дозора", 156, 10, G + "patrol", "navy_experience = 15", icon="defence")
    focus("escort_school", "Школа конвойных командиров", 154, 11, "guard",
          block("add_tech_bonus", f"name = {P}escort_school bonus = 0.5 uses = 1 category = mio_cat_tech_all_destroyer_and_modules"))
    focus("dockyards", "Островные верфи", 154, 12, "escort_school",
          building(capital, "dockyard") + " " + building(middle, "dockyard"), port(capital) + " " + port(middle))
    focus("escort_command", "Единое командование эскортом", 154, 13, "dockyards", f"add_ideas = {P}escort_command")
    focus("watch", "Служба наблюдения за берегом", 158, 11, "guard", "navy_experience = 10 add_war_support = 0.03")
    focus("coastal_forts", "Оборона подходов", 158, 12, "watch",
          " ".join(building(sid, "coastal_bunker") for sid in port_ids), either(*(port(sid) for sid in port_ids)))
    focus("garrisons", "Резерв портовых гарнизонов", 158, 13, "coastal_forts",
          equipment("infantry_equipment_1", 800) + " " + equipment("support_equipment_1", 200))
    focus("autonomy", "Собственные морские пути", 156, 14, ("escort_command", "garrisons"),
          convoys(30) + f" add_ideas = {P}own_routes", f"{operational} has_completed_focus = {G}independent")

    tree = mod / "common/national_focus/generic.txt"
    original = tree.read_text(encoding="utf-8-sig")
    chunk = "\n".join((BEGIN, *rows, END, ""))
    updated, count = re.subn(rf"(?ms)^{BEGIN}\n.*?^{END}\n", lambda _: chunk, original, count=1)
    if not count:
        end = original.rindex("}")
        updated = original[:end] + chunk + original[end:]
    tree.write_text(updated, encoding="utf-8", newline="\n")

    init = when(f"NOT = {{ has_variable = {STOCK} }}", f"set_variable = {{ var = {STOCK} value = 30 }}")
    write(mod, f"common/scripted_effects/{P}trade.txt", f"{P}init = {{ {init} }}\n")
    monthly = " ".join(when(port(sid), stock(2)) for sid in port_ids)
    write(mod, f"common/on_actions/{P}trade.txt", f"""on_actions = {{
    on_startup = {{ effect = {{ {trv} = {{ {P}init = yes }} }} }}
    on_monthly = {{ effect = {{
        {when(f'tag = {trv}', f'{P}init = yes ' + when(f'has_completed_focus = {G}grass', monthly))}
    }} }}
}}
""")

    category = P + "trade"
    active = f"has_completed_focus = {G}grass"
    loc[category] = "Трава и морская торговля"
    loc[category + "_desc"] = (f"Трава на складах: [?{STOCK}|0]/100. Каждый действующий порт даёт +2 в месяц. "
                               "Для вывоза нужны Травопорт, второй порт и 60 конвоев (40 после открытия биржи).")
    write(mod, f"common/decisions/categories/{P}trade.txt",
          f"{category} = {{ icon = generic_propaganda allowed = {{ original_tag = {trv} }} visible = {{ {active} }} }}\n")
    decisions = []

    def decision(key, title, desc, cost, cooldown, gate, effect, ai="factor = 1"):
        did = P + key
        loc[did], loc[did + "_desc"] = title, desc
        decisions.append(f"""    {did} = {{
        icon = generic_propaganda cost = {cost} days_re_enable = {cooldown}
        available = {{ {active} {gate} }}
        complete_effect = {{ {when(f'{active} {gate}', effect)} }}
        ai_will_do = {{ {ai} }}
    }}""")

    decision("domestic", "Островные запасы", "На островных рынках открывают часть запасов для местных семей и экипажей.",
             25, 120, minimum(15), stock(-15) + " add_stability = 0.02", "factor = 1 modifier = { factor = 0 stability > 0.70 }")
    decision("exports", "Экспортная партия", "В Травопорте сверяют вес партий перед отплытием.", 0, 90,
             f"{operational} {minimum(20)}", stock(-20) + " add_political_power = 35 " + when(exchange, "add_political_power = 10"))
    decision("transport", "Резерв для островных перевозок", "Часть торговых судов на время переводят на островные рейсы.",
             0, 120, f"has_completed_focus = {P}routes has_equipment = {{ convoy > 29 }}",
             equipment("convoy_1", -15) + f" add_timed_idea = {{ idea = {P}local_transport days = 120 }}", "factor = 0")
    decision("emergency", "Временный вывоз запасов", "Купцы обменивают часть запасов на суда для восстановления рейсов.",
             20, 120, f"has_completed_focus = {P}standards NOT = {{ {operational} }} {minimum(15)} {port(capital)}",
             stock(-15) + " " + convoys(20), "factor = 1 modifier = { factor = 0 has_equipment = { convoy > 59 } }")

    events = []
    namespace = P + "events"
    loc[namespace + ".1.t"] = "Новые покупатели"
    loc[namespace + ".1.d"] = "Купеческие представители готовы согласовать календарь отгрузок. Совет поручает портовым конторам отправить предложение."
    loc[namespace + ".1.a"] = "Внести в книги"
    events.append(f"country_event = {{ id = {namespace}.1 title = {namespace}.1.t desc = {namespace}.1.d "
                  f"is_triggered_only = yes option = {{ name = {namespace}.1.a }} }}")
    for number, (key, lore, title) in enumerate((("brit", "BRT", "Бриттан"), ("soy", "SOY", "Соевая Республика")), 2):
        partner = tags[lore]
        contract, pending = f"{P}{key}_contract", f"{P}{key}_pending"
        peace = f"country_exists = {partner} NOT = {{ has_war_with = {partner} }}"
        agreement = f"has_country_flag = {contract}"
        request = f"{operational} {peace} has_completed_focus = {P}{key}_market NOR = {{ has_country_flag = {pending} {agreement} }}"
        eid = f"{namespace}.{number}"
        decision(f"{key}_offer", f"Предложить контракт — {title}", "Купцы отправляют расписание будущих поставок.",
                 20, 180, request, f"set_country_flag = {{ flag = {pending} days = 180 }} {partner} = {{ country_event = {{ id = {eid} }} }}")
        opinion = block("add_opinion_modifier", f"target = {partner} modifier = {P}merchant_ties")
        reciprocal = block(partner, block("add_opinion_modifier", f"target = {trv} modifier = {P}merchant_ties"))
        decision(f"{key}_shipment", f"Отправить груз — {title}", "Суда грузят согласованные партии Травы.",
                 0, 90, f"{operational} {peace} {agreement} {minimum(15)}",
                 f"{stock(-15)} add_political_power = 30 {opinion} {reciprocal}")
        loc.update({eid + ".t": "Контракт на Траву", eid + ".d": "Торговый представитель Федерации просит закрепить сроки поставок и доступ к причалам.",
                    eid + ".a": "Принять условия", eid + ".b": "Отклонить предложение"})
        valid = f"{operational} {peace} has_country_flag = {pending} NOT = {{ {agreement} }}"
        events.append(f"""country_event = {{
    id = {eid} title = {eid}.t desc = {eid}.d is_triggered_only = yes
    option = {{ name = {eid}.b ai_chance = {{ factor = 20 }}
        {trv} = {{ clr_country_flag = {pending} }}
    }}
    option = {{ name = {eid}.a ai_chance = {{ factor = 80 }}
        {trv} = {{ {when(valid, f'set_country_flag = {{ flag = {contract} days = 360 }}')} clr_country_flag = {pending} }}
    }}
}}""")
    write(mod, f"common/decisions/{P}trade.txt", f"{category} = {{\n" + "\n".join(decisions) + "\n}\n")
    write(mod, f"events/{P}events.txt", f"add_namespace = {namespace}\n\n" + "\n\n".join(events) + "\n")
    loc[P + "merchant_ties"] = "Контракт на Траву"
    write(mod, f"common/opinion_modifiers/{P}trade.txt",
          f"opinion_modifiers = {{ {P}merchant_ties = {{ value = 15 months = 6 }} }}\n")
    ideas = []
    for key, title, desc, modifier in (
        ("local_budgets", "Согласованные бюджеты", "Островные казначеи заранее знают долю на рынки и переправы.", "stability_factor = 0.05"),
        ("central_supply", "Единое снабжение", "Федеральные диспетчеры распределяют грузы без повторных рейсов.", "supply_consumption_factor = -0.05"),
        ("escort_command", "Командование эскортом", "Сторожевые корабли работают по общему расписанию связи.", "naval_coordination = 0.05"),
        ("own_routes", "Собственные морские пути", "Федеральные верфи держат заказы для островных перевозчиков.", "production_speed_dockyard_factor = 0.05"),
        ("local_transport", "Резерв островных перевозок", "Местные рейсы берут на себя самые срочные грузы.", "supply_consumption_factor = -0.05"),
    ):
        fid = P + key
        loc[fid], loc[fid + "_desc"] = title, desc
        ideas.append(f"{fid} = {{ picture = generic_political_support allowed = {{ always = no }} modifier = {{ {modifier} }} }}")
    write(mod, f"common/ideas/{P}trade.txt", "ideas = { country = {\n" + "\n".join(ideas) + "\n} }\n")
    for language in ("russian", "english"):
        L.write_yml(mod / f"localisation/{language}/{P}l_{language}.yml", language,
                    [(key, value if language == "russian" else L.translit(value)) for key, value in loc.items()])
    print(f"Travinnaya: {len(rows)} focuses, ports {port_ids}, Grass trade and overseas contracts")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mod", type=Path, default=Path(L.DEFAULT_MOD))
    build(parser.parse_args().mod)
