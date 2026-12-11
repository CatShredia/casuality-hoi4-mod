"""Build the Soy Republic's five political paths, parliament and national focuses."""
import argparse
import random
import re
from pathlib import Path

import lore_data as L
from fix_vanilla_leftovers import parse
from make_dmitrov import block, either, when
from make_regional_focuses import convoys, focus_text, write

P = "ktits_soy_"
DOC = "Soy-Republic-Focus-Tree.md"
BEGIN, END = "# BEGIN KTITS SOY FOCUSES", "# END KTITS SOY FOCUSES"
MANDATE = P + "mandate"
CONTROL = "is_owned_and_controlled_by = ROOT is_core_of = ROOT"
VANILLA = Path("D:/SteamLibrary/steamapps/common/Hearts of Iron IV")
LAWS = ("limited_conscription", "extensive_conscription", "service_by_requirement", "all_adults_serve", "scraping_the_barrel")
PATHS = ("dem", "npt", "red", "kaz", "tech")


def threshold(amount):
    return block("check_variable", f"var = {MANDATE} value = {amount} compare = greater_than_or_equals")


def mandate(amount):
    return (block("add_to_variable", f"var = {MANDATE} value = {amount}") + " "
            + block("clamp_variable", f"var = {MANDATE} min = 0 max = 100") + f" {P}update = yes")


def negate(trigger):
    return block("NOT", block("AND", trigger))


def focus_id(key):
    return P + key


def done(key):
    return f"has_completed_focus = {focus_id(key)}"


def tech_bonus(key, category):
    return block("add_tech_bonus", f"name = {P + key} bonus = 0.5 uses = 1 category = {category}")


def equipment(kind, amount):
    return block("add_equipment_to_stockpile", f"type = {kind} amount = {amount} producer = ROOT")


def law_file(mod, soy):
    relative = "common/ideas/_manpower.txt"
    cleaned = mod / relative
    src = cleaned if cleaned.is_file() else VANILLA / relative
    source = src.read_text(encoding="utf-8-sig")
    source = re.sub(r"(?m)^[ \t]*[^\n]*# KTITS SOY MANDATE\n", "", source)
    insertions = []
    for key, start, opening, end, parent, _ in parse(source):
        if key != "available" or parent not in LAWS:
            continue
        limit = threshold(40) if parent == LAWS[0] else threshold(70) + " has_defensive_war = yes"
        unrestricted = negate(f"original_tag = {soy} has_government = democratic")
        gate = either(unrestricted, block("AND", limit)) if parent in LAWS[:2] else unrestricted
        insertions.append((opening + 1, "\n\t\t\t\t" + gate + " # KTITS SOY MANDATE"))
    if len(insertions) != len(LAWS):
        raise ValueError("Unexpected vanilla mobilization law structure")
    for pos, gate in sorted(insertions, reverse=True):
        source = source[:pos] + gate + source[pos:]
    write(mod, relative, source)


def build(mod):
    mod = Path(mod)
    info = L.load_mod(mod)
    tags = {lore: tag for tag, lore in info["tag2lore"].items()}
    soy, reich, kaz, sov, musi = (tags[key] for key in ("SOY", "TMR", "CSL", "SVS", "MUS"))
    states = info["states"]
    names, _, _ = L.assign_state_names(info, "lore", random.Random(0))
    own = {name: sid for sid, name in names.items() if states[sid]["owner"] == soy}
    capital, boston, spring, washington, chicago = (own[name] for name in
        ("Поридж-Сити", "Нью-Бостон", "Спрингфилд", "Вашингтаун", "Чикагтаун"))
    def starting_capital(tag):
        country, = (mod / "history/countries").glob(f"{tag} - *.txt")
        return int(re.search(r"(?m)^\s*capital\s*=\s*(\d+)", country.read_text(encoding="utf-8-sig"))[1])

    reich_cap, kaz_cap = map(starting_capital, (reich, kaz))
    bases = (685, 686)
    if any(states[sid]["owner"] != soy for sid in bases):
        raise ValueError("Soy Republic is missing a Musi enclave")
    navy_port = CONTROL + " naval_base > 0"
    home_port = navy_port + " NOR = { state = 685 state = 686 }"
    centroids, _ = L.province_centroids(mod)
    britain = states[starting_capital(tags["BRT"])]["provs"]
    british_x, british_y = (sum(centroids[p][axis] for p in britain) / len(britain) for axis in (0, 1))
    port_locations = [
        (sid, int(province)) for sid in own.values() if sid not in bases
        for province in re.findall(r"(\d+)\s*=\s*\{[^{}]*?\bnaval_base\s*=\s*[1-9]\d*",
                                   Path(states[sid]["file"]).read_text(encoding="utf-8-sig"))
    ]
    strait_ports = sorted(port_locations, key=lambda port: (
        (centroids[port[1]][0] - british_x) ** 2 + (centroids[port[1]][1] - british_y) ** 2, port
    ))[:2]
    if len(strait_ports) != 2:
        raise ValueError("Soy Republic needs two mainland ports for the strait's defenses")
    democracy = f"original_tag = {soy} has_government = democratic"
    independent = "is_subject = no"
    protected_peace = lambda tag: f"country_exists = {tag} NOT = {{ has_war_with = {tag} }}"
    army = "army_experience"
    navy = "navy_experience"
    loc = {}
    focuses = []
    descriptions = focus_text(DOC)

    def construction(kind, amount=1, province=None):
        slots = f"add_extra_state_shared_building_slots = {amount} " if kind in {"industrial_complex", "arms_factory", "dockyard"} else ""
        port_limit = (f" province = {province}" if province else
                      " province = { limit_to_naval_base = yes }" if kind in {"naval_base", "coastal_bunker"} else "")
        return slots + block("add_building_construction", f"type = {kind} level = {amount} instant_build = yes{port_limit}")

    def develop(sid, kind, amount=1):
        return block(sid, when(CONTROL, construction(kind, amount)))

    def develop_random(gate, kind, amount=1):
        return block("random_owned_controlled_state", block("limit", gate) + " " + construction(kind, amount))

    def province_building(sid, province, kind):
        condition = navy_port if kind == "coastal_bunker" else CONTROL
        return block(sid, when(condition, construction(kind, province=province)))

    def idea(key):
        return f"add_ideas = {P + key}"

    def rule_ai(path, base):
        other = either(*(block("has_game_rule", f"rule = {P}path option = {key}") for key in PATHS if key != path))
        return f"factor = {base} modifier = {{ factor = 0 {other} }} modifier = {{ factor = 25 has_game_rule = {{ rule = {P}path option = {path} }} }}"

    def focus(key, title, x, y, reward, parent=None, available="", exclusive=(), ai="factor = 12"):
        fid = focus_id(key)
        days, desc = descriptions[title]
        loc[fid], loc[fid + "_desc"] = title, desc
        fields = [f"id = {fid}", "icon = GFX_goal_generic_political_pressure", f"x = {x}", f"y = {y}",
                  f"cost = {days // 7}"]
        fields.append(block("prerequisite", f"focus = {focus_id(parent)}") if parent
                      else block("allow_branch", f"original_tag = {soy}"))
        if available:
            fields += [block("available", available), "cancel_if_invalid = yes", "continue_if_invalid = no"]
        if key == "npt":
            fields.append(block("allow_branch", f"has_country_flag = {P}hearings"))
        if exclusive:
            fields.append(block("mutually_exclusive", " ".join(f"focus = {focus_id(other)}" for other in exclusive)))
        fields += [block("completion_reward", reward), block("ai_will_do", ai)]
        focuses.append("\tfocus = {\n\t\t" + "\n\t\t".join(fields) + "\n\t}")

    def line(parent, x, y, rows):
        for offset, (key, title, reward, gate) in enumerate(rows):
            focus(key, title, x, y + offset, reward, parent, gate)
            parent = key

    def change_regime(group, leader, spirit):
        return (f"set_politics = {{ ruling_party = {group} elections_allowed = no }} "
                f"promote_character = {{ character = {P + leader} ideology = {LEADERS[leader][1]} }} "
                f"remove_ideas = {P}peaceful remove_ideas = {P}contracts {idea(spirit)} {P}update = yes")

    focus("session", "Сессия в Поридж-Сити", 121, 7, "add_political_power = 50", ai="factor = 1000")
    beginnings = {
        "dem": ("Подтвердить мандат Ефимова", 110, "add_stability = 0.05", "", 100),
        "npt": ("Закрытый комитет НПТ", 115, "add_popularity = { ideology = fascism popularity = 0.10 }", f"has_country_flag = {P}hearings", 25),
        "red": ("Съезд заводских советов", 121, "add_popularity = { ideology = communism popularity = 0.10 }", "", 22),
        "kaz": ("Посольство Священного-Архо-Казуала", 127,
                f"add_opinion_modifier = {{ target = {kaz} modifier = {P}ties }} ktits_soy_casual_growth = yes", protected_peace(kaz), 15),
        "tech": ("Совет инженеров", 133, "add_popularity = { ideology = neutrality popularity = 0.10 }", "", 25),
    }
    for key, (title, x, reward, extra, weight) in beginnings.items():
        focus(key, title, x, 8, reward, "session", f"{democracy} {independent} {extra}",
              tuple(other for other in PATHS if other != key), rule_ai(key, weight))
    democratic = "has_government = democratic"
    fascist = "has_government = fascism"
    communist = "has_government = communism"
    casual = "has_government = casuality"
    technocrat = "has_country_leader_ideology = technocracy"
    line("dem", 110, 9, (
        ("budget", "Гражданский бюджет", develop(capital, "industrial_complex") + " " + develop(boston, "industrial_complex"), democratic),
        ("contracts", "Служба по контракту", f"remove_ideas = {P}peaceful {idea('contracts')} {army} = 10", democratic + " " + threshold(40)),
        ("cities", "Живые города", "add_stability = 0.03 " + develop(spring, "infrastructure"), democratic),
        ("deterrence", "Сдерживание в проливе", f"{navy} = 15 add_war_support = 0.03 {mandate(10)}", democratic),
        ("dem_final", "Соевая демократия", idea("civil_program"), democratic),
    ))
    line("npt", 115, 9, (
        ("npt_rule", "НПТ у руля", change_regime("fascism", "npt_chair", "npt_regime"), democratic),
        ("npt_congress", "Кому принадлежит НПТ", "add_political_power = 40", fascist),
    ))
    reich_peace = protected_peace(reich) + f" {reich} = {{ is_subject = no }}"
    reich_enemy = (reich_peace + f" NOR = {{ is_in_faction_with = {reich} has_truce_with = {reich} "
                   f"has_non_aggression_pact_with = {reich} }} {independent}")
    focus("reich_alliance", "Соглашение с рейхом", 113, 11, "add_political_power = 20", "npt_congress", fascist + " " + reich_peace, ("reich_challenge",))
    focus("reich_schools", "Две школы НПТ", 113, 12, f"{army} = 15 " + tech_bonus("reich_industry", "industry"),
          "reich_alliance", fascist + f" is_in_faction_with = {reich}")
    focus("reich_challenge", "Первенство Поридж-Сити", 117, 11, "add_war_support = 0.10",
          "npt_congress", f"{fascist} {reich_enemy}", ("reich_alliance",))
    focus("reich_war", "Поход на Барбинсберг", 117, 12, f"create_wargoal = {{ type = annex_everything target = {reich} }}",
          "reich_challenge", fascist + " " + reich_enemy)
    focus("reich_success", "Единый съезд НПТ", 117, 13, f"add_political_power = 75 {idea('npt_success')}",
          "reich_war", fascist + f" {reich_cap} = {{ is_controlled_by = ROOT }}")

    line("red", 121, 9, (
        ("red_rule", "Власть революционных советов", change_regime("communism", "red_chair", "red_regime"), democratic),
        ("orders", "Коллективные заказы", develop(chicago, "industrial_complex") + " " + develop(spring, "industrial_complex"), communist),
        ("bureau", "Международное бюро", "add_political_power = 50", communist),
        ("couriers", "Проводники революции", f"{army} = 10", communist),
        ("revolution", "Объявить международную революцию", "add_war_support = 0.05", communist),
        ("congress", "Съезд новых республик", "add_political_power = 50 " + tech_bonus("red_industry", "industry"),
         communist + " any_allied_country = { has_government = communism is_subject = no }"),
    ))

    oath_gate = f"{independent} {protected_peace(kaz)} {kaz} = {{ is_subject = no ktits_is_kazualia = yes }} {democracy}"
    subject = f"is_subject_of = {kaz}"
    claim = either(f"has_country_flag = {P}accepted_throne",
                   block("AND", f"has_country_flag = {P}contested_throne {kaz_cap} = {{ is_owned_and_controlled_by = ROOT }}"))
    line("kaz", 127, 9, (
        ("oath", "Присяга Ставке", f"{kaz} = {{ country_event = {{ id = {P}events.2 }} }}", oath_gate),
        ("access", "Доступ к престолу", "add_political_power = 50", f"{subject} {casual}"),
        ("last", "Последнее заседание Ставки", f"{kaz} = {{ country_event = {{ id = {P}events.3 }} }}", f"{subject} {casual}"),
        ("throne", "Принять титул", f"{P}transfer_throne = yes", casual + " " + claim),
        ("books", "Имперские книги", "add_political_power = 50 add_to_variable = { var = ktits_kaz_faith value = 5 } "
         "clamp_variable = { var = ktits_kaz_faith min = 0 max = 1000 }", "ktits_is_kazualia = yes"),
    ))

    nuclear = either(block("AND", 'has_dlc = "Gotterdammerung" has_tech = thermonuclear_bombs'),
                     block("AND", 'NOT = { has_dlc = "Gotterdammerung" } has_tech = nukes'))
    line("tech", 133, 9, (
        ("direction", "Чрезвычайная дирекция", change_regime("neutrality", "tech_chair", "tech_regime"), democratic),
        ("labs", "Государственные лаборатории", "add_research_slot = 1", technocrat),
        ("atom", "Атомный проект", 'if = { limit = { has_dlc = "Gotterdammerung" } '
         f"{idea('atomic_labs')} }} else = {{ add_tech_bonus = {{ name = {P}atom bonus = 0.5 uses = 1 technology = atomic_research }} }}", technocrat),
        ("thermo", "Термоядерная программа", idea("nuclear_labs"), technocrat + " has_tech = atomic_research"),
        ("crisis", "Советский кризис", f"country_event = {{ id = {P}events.4 }}", f"{technocrat} {nuclear} country_exists = {sov}"),
    ))

    focus("industry", "Промышленная перепись", 145, 7, "add_political_power = 35")
    line("industry", 142, 8, (
        ("boston", "Мастерские Нью-Бостона", develop(boston, "industrial_complex"), block(boston, CONTROL)),
        ("chicago", "Станки Чикагтауна", develop(chicago, "arms_factory"), block(chicago, CONTROL)),
        ("design", "Конструкторские заказы", tech_bonus("engineering", "industry"), ""),
    ))
    line("industry", 145, 8, (
        ("spring", "Склады Спрингфилда", develop(spring, "infrastructure"), block(spring, CONTROL)),
        ("cities_supply", "Городское снабжение", develop(spring, "industrial_complex"), block(spring, CONTROL)),
        ("trade_reserve", "Торговый резерв", convoys(25) + " add_political_power = 35", ""),
    ))
    line("industry", 148, 8, (
        ("university", "Технический университет Вашингтауна", tech_bonus("electronics", "electronics"), block(washington, CONTROL)),
        ("columbina", "Связь через Колумбину", develop(washington, "infrastructure"), block(washington, CONTROL)),
    ))
    focus("navy", "Карта Технического пролива", 157, 7, f"{navy} = 15")
    line("navy", 154, 8, (
        ("seattle", "Верфи Сиэттлвилла", develop_random(home_port, "dockyard", 2), block("any_owned_state", home_port)),
        ("escort", "Эскорт торговых судов", convoys(25) + " " + tech_bonus("escort", "mio_cat_tech_all_destroyer_and_modules"), ""),
        ("ocean", "Океанский дозор", idea("ocean_watch"), ""),
    ))
    enclaves = navy_port + " " + either(*(f"state = {sid}" for sid in bases))
    line("navy", 157, 8, (
        ("middle_sea", "Порты Среднего моря", f"{navy} = 15 " + convoys(20), ""),
        ("distant_bases", "Смена у дальних причалов", develop_random(enclaves, "naval_base"), block("any_owned_state", enclaves)),
        ("musi", "Морской договор с Муси", f"{musi} = {{ country_event = {{ id = {P}events.5 }} }}", protected_peace(musi)),
    ))
    line("navy", 160, 8, (
        ("watch", "Береговые наблюдатели", f"{navy} = 10 add_war_support = 0.03", ""),
        ("strait", "Опорные пункты пролива", " ".join(province_building(sid, province, "coastal_bunker")
         for sid, province in strait_ports), either(*(block(sid, navy_port) for sid, _ in strait_ports))),
    ))
    focus("army", "Кадровая армия", 169, 7, f"{army} = 15")
    line("army", 167, 8, (
        ("ncos", "Школа сержантов", tech_bonus("infantry", "infantry_weapons"), ""),
        ("signals", "Резерв связи и ремонта", equipment("support_equipment_1", 250), ""),
        ("cover", "Районы прикрытия", f"{army} = 10 " + " ".join(
            province_building(sid, max(states[sid]["vps"], key=lambda vp: vp[1])[0], "bunker")
            for sid in (capital, chicago)), ""),
    ))
    coast = CONTROL + " is_coastal = yes"
    line("army", 171, 8, (
        ("air", "Авиационные мастерские", "air_experience = 10 " + tech_bonus("fighters", "light_fighter"), ""),
        ("coast_air", "Истребители над побережьем", "air_experience = 15 " + develop_random(coast, "air_base"), block("any_owned_state", coast)),
    ))
    line("design", 142, 11, (
        ("civil_tools", "Станки для гражданских мастерских", develop(boston, "industrial_complex"), block(boston, CONTROL)),
        ("parts", "Общий стандарт деталей", tech_bonus("parts", "industry"), ""),
        ("reserve_orders", "Городские резервы промышленности", develop(chicago, "arms_factory") + " add_political_power = 25", block(chicago, CONTROL)),
    ))
    line("trade_reserve", 145, 11, (
        ("markets", "Ярмарки Поридж-Сити", "add_stability = 0.02 " + develop(capital, "industrial_complex"), block(capital, CONTROL)),
        ("rail_supply", "Диспетчеры Охайо", develop(spring, "infrastructure") + " add_political_power = 25", block(spring, CONTROL)),
        ("deliveries", "Гражданские транспортные заказы", equipment("motorized_equipment_1", 150), ""),
    ))
    line("columbina", 148, 10, (
        ("technical_schools", "Практика городских колледжей", "add_to_variable = { var = ktits_spec_own value = 5 } ktits_education_update = yes", ""),
        ("engineering_grants", "Гранты университетских лабораторий", tech_bonus("laboratory", "electronics"), ""),
        ("campus", "Лабораторный квартал Вашингтауна", "add_research_slot = 1", block(washington, CONTROL)),
    ))
    line("ocean", 154, 11, (
        ("repair_docks", "Приёмные доки торгового флота", develop_random(home_port, "dockyard"), block("any_owned_state", home_port)),
        ("rescue", "Спасательная служба пролива", f"{navy} = 15 " + convoys(20), ""),
        ("convoy_command", "Графики заморских конвоев", idea("convoy_service"), ""),
    ))
    line("musi", 157, 11, (
        ("island_stores", "Ремонтные склады в Муси", develop_random(enclaves, "dockyard"), block("any_owned_state", enclaves)),
        ("watch_posts", "Связь с дальними причалами", "navy_experience = 10 air_experience = 10", block("any_owned_state", enclaves)),
        ("relay", "Патруль Среднего моря", convoys(25) + " add_war_support = 0.03", block("any_owned_state", enclaves)),
    ))
    line("strait", 160, 10, (
        ("charts", "Карты подходов к Брутту", tech_bonus("charts", "naval_equipment"), ""),
        ("rapid_repair", "Проекты сменного дозора", "navy_experience = 20", ""),
        ("coast_supply", "Береговые запасы флота", equipment("support_equipment_1", 150) + " " + convoys(15), ""),
    ))
    line("cover", 167, 11, (
        ("medics", "Городские медпункты резерва", "army_experience = 10 " + equipment("support_equipment_1", 150), ""),
        ("barracks", "Пункты сбора гарнизонов", "add_manpower = 2500 army_experience = 10", ""),
        ("officers", "Обучение кадровых рот", idea("cadre_training"), ""),
    ))
    line("coast_air", 171, 10, (
        ("air_observers", "Береговая служба оповещения", "air_experience = 15", ""),
        ("air_tools", "Запчасти для дежурных эскадрилий", tech_bonus("air_tools", "light_fighter"), ""),
        ("air_network", "Смены аэродромного дозора", idea("air_watch"), ""),
    ))
    tree = mod / "common/national_focus/generic.txt"
    original = tree.read_text(encoding="utf-8-sig")
    addition = "\n".join((BEGIN, *focuses, END, ""))
    updated, count = re.subn(rf"(?ms)^{BEGIN}\n.*?^{END}\n", lambda _: addition, original, count=1)
    if not count:
        end = original.rindex("}")
        updated = original[:end] + addition + original[end:]
    if len(focuses) != len(descriptions) or len(focuses) != 82:
        raise ValueError(f"Expected all 82 national focuses; got {len(focuses)}")
    tree.write_text(updated, encoding="utf-8", newline="\n")
    mechanics(mod, loc, tags, democracy, oath_gate, claim, kaz_cap, reich_peace, nuclear)
    law_file(mod, soy)
    print("Soy Republic: 82 national focuses, parliament, five paths and foreign decisions")


LEADERS = {
    "npt_chair": ("Председатель комитета НПТ", "fascism_ideology"),
    "red_chair": ("Председатель революционных советов", "marxism"),
    "kaz_chair": ("Наместник Ставки", "casuality_ideology"),
    "tech_chair": ("Директор Совета инженеров", "technocracy"),
}

def mechanics(mod, loc, tags, democracy, oath_gate, claim, kaz_cap, reich_peace, nuclear):
    soy, reich, kaz, sov, musi = (tags[key] for key in ("SOY", "TMR", "CSL", "SVS", "MUS"))
    peace = "has_war = no"
    defense = "has_defensive_war = yes"
    interval = P + "peace_months"
    namespace = P + "events"
    limited = either(*(f"has_idea = {law}" for law in LAWS))
    extensive = either(*(f"has_idea = {law}" for law in LAWS[1:]))
    prohibited = either(block("AND", negate(threshold(40)) + " " + limited),
                        block("AND", threshold(40) + " " + extensive))
    clear_levels = " ".join(f"remove_ideas = {P}{level}" for level in ("low", "medium", "high"))
    reconcile = " ".join((
        when(f"{democracy} {threshold(70)} {negate('has_idea = ' + P + 'high')}", clear_levels + f" add_ideas = {P}high"),
        block("else_if", f"limit = {{ {democracy} {threshold(40)} {negate(threshold(70))} NOT = {{ has_idea = {P}medium }} }} {clear_levels} add_ideas = {P}medium"),
        block("else_if", f"limit = {{ {democracy} {negate(threshold(40))} NOT = {{ has_idea = {P}low }} }} {clear_levels} add_ideas = {P}low"),
        block("else_if", f"limit = {{ {negate(democracy)} OR = {{ has_idea = {P}low has_idea = {P}medium has_idea = {P}high }} }} {clear_levels}"),
    ))
    start = f"set_variable = {{ var = {MANDATE} value = 30 }} set_variable = {{ var = {interval} value = 0 }}"
    record = f"set_country_flag = {P}democracy_active {start}"
    return_to_dem = when(f"{democracy} NOT = {{ has_country_flag = {P}democracy_active }}", record)
    expire = when(f"NOT = {{ has_government = democratic }} has_country_flag = {P}democracy_active",
                  f"clr_country_flag = {P}democracy_active")
    window = f"check_variable = {{ var = {interval} value = 5 compare = greater_than_or_equals }}"
    downgrade = when(threshold(40), "add_ideas = limited_conscription") + " else = { add_ideas = volunteer_only }"
    monthly = (when(defense, mandate(3) + f" set_variable = {{ var = {interval} value = 0 }}")
               + " " + block("else_if", f"limit = {{ {peace} }} {mandate(-1)} add_to_variable = {{ var = {interval} value = 1 }} "
                                        + when(window + " " + prohibited, downgrade))
               + f" else = {{ set_variable = {{ var = {interval} value = 0 }} }}")
    effects = f"""
{P}startup = {{
    if = {{
        limit = {{ NOT = {{ has_country_flag = {P}initialized }} }}
        set_country_flag = {P}initialized
        {when(democracy, record + f' add_ideas = volunteer_only add_ideas = {P}peaceful {P}update = yes')}
        country_event = {{ id = {namespace}.1 }}
    }}
}}
{P}update = {{ {reconcile} }}
{P}month = {{ {P}startup = yes {expire} {return_to_dem} {when(democracy, monthly)} {P}update = yes }}
{P}casual_growth = {{
    add_to_variable = {{ var = ktits_casuality value = 5 }}
    clamp_variable = {{ var = ktits_casuality min = 0 max = 100 }}
    ktits_casuality_update = yes
}}
{P}transfer_throne = {{
    if = {{
        limit = {{ {claim} NOT = {{ has_country_flag = {P}throne_transferred }} }}
        set_country_flag = {P}throne_transferred
        {when(f'is_subject_of = {kaz}', block(kaz, f'end_puppet = {soy}'))}
        {kaz} = {{ set_country_flag = {P}throne_lost }}
        ktits_kaz_start = yes
        {when(f'{kaz} = {{ has_variable = ktits_kaz_faith }}',
              f'set_variable = {{ var = ktits_kaz_faith value = {kaz}.ktits_kaz_faith }}')}
        {when(f'{kaz} = {{ has_variable = ktits_kaz_inner }}',
              f'set_variable = {{ var = ktits_kaz_inner value = {kaz}.ktits_kaz_inner }}')}
        ktits_kaz_inner_update = yes
        remove_ideas = {P}kaz_regime
        promote_character = {{ character = {P}kaz_ruler ideology = casuality_ideology }}
        {kaz} = {{
            remove_ideas = ktits_eco_casual_society
            remove_ideas = ktits_kaz_britt_influence
            add_ideas = civilian_economy
            add_ideas = volunteer_only
            set_variable = {{ var = ktits_kaz_faith value = 0 }}
            if = {{ limit = {{ has_dynamic_modifier = {{ modifier = ktits_kaz_inner_dm }} }} remove_dynamic_modifier = {{ modifier = ktits_kaz_inner_dm }} }}
        }}
    }}
}}
""".lstrip()
    write(mod, f"common/scripted_effects/{P}policy.txt", effects)
    write(mod, f"common/on_actions/{P}policy.txt", f"""on_actions = {{
    on_startup = {{ effect = {{ {soy} = {{ {P}startup = yes }} }} }}
    on_monthly = {{ effect = {{ if = {{ limit = {{ tag = {soy} }} {P}month = yes }} }} }}
}}
""")

    categories = {
        "parliament": ("Парламент Поридж-Сити", f"Оборонный мандат: [?{MANDATE}|0]/100. Пороги: 40 и 70. После пяти мирных месяцев палата пересматривает призыв.", democracy),
        "npt_deals": ("Съезд НПТ", "Комитет ведёт переговоры с рейхом и ищет сторонников среди соседей.", f"has_government = fascism {done('npt_congress')}"),
        "red_deals": ("Международное бюро", "Советы поддерживают зарубежные рабочие движения и ищут союзников.", f"has_government = communism {done('couriers')}"),
        "kaz_deals": ("Дела Ставки", "В канцелярии ждут ответа на присягу.", f"{done('oath')} {negate(done('throne'))}"),
        "atomic_deals": ("Советский кризис", "Дирекция решает, даст ли новая программа преимущество в противостоянии.", f"{done('crisis')} has_country_leader_ideology = technocracy"),
    }
    for key, (title, desc, _) in categories.items():
        loc[P + key], loc[P + key + "_desc"] = title, desc
    write(mod, f"common/decisions/categories/{P}policy.txt", "\n".join(
        f"{P + key} = {{ icon = generic_propaganda allowed = {{ original_tag = {soy} }} visible = {{ {visible} }} }}"
        for key, (_, _, visible) in categories.items()) + "\n")

    decisions = {key: [] for key in categories}

    def decision(category, key, title, desc, cost, gate, reward, repeat=0, ai="factor = 1", target=None):
        fid = P + key
        loc[fid], loc[fid + "_desc"] = title, desc
        gate = categories[category][2] + " " + gate
        targeting = "" if target is None else f"targets = {{ {' '.join(tags.values())} }} target_trigger = {{ FROM = {{ {target} }} }}"
        check = gate if target is None else f"{gate} FROM = {{ {target} }}"
        time = f"days_re_enable = {repeat}" if repeat else "fire_only_once = yes"
        decisions[category].append(f"""    {fid} = {{
        icon = generic_propaganda cost = {cost} {time} {targeting}
        available = {{ {check} }}
        complete_effect = {{ {when(check, reward)} }}
        ai_will_do = {{ {ai} }}
    }}""")

    decision("parliament", "hearings", "Провести слушания о готовности", "Офицеры и депутаты обсуждают мобилизационную смету.", 40,
             negate(threshold(91)), mandate(10) + " add_stability = -0.01", 120, "factor = 2")
    decision("parliament", "defense_budget", "Оборонная смета", "Палата утверждает расходы на пополнение частей.", 50,
             defense + " " + negate(threshold(81)), mandate(20) + " add_war_support = 0.05", 180, "factor = 10")
    decision("parliament", "civil_orders", "Вернуть гражданские заказы", "Гражданские заводы получают следующую очередь поставок.", 25,
             peace + " " + threshold(15), mandate(-15) + " add_stability = 0.03", 180, "factor = 0")
    decision("parliament", "secret", "Закрытые слушания", "Палата назначает закрытое заседание по просьбе части депутатов.", 35,
             f"{done('session')} " + either("stability < 0.45", threshold(70),
                                           f"AND = {{ is_ai = yes has_game_rule = {{ rule = {P}path option = npt }} }}")
             + " " + " ".join(negate(done(key)) for key in PATHS),
             f"set_country_flag = {P}hearings mark_focus_tree_layout_dirty = yes",
             ai=f"factor = 0 modifier = {{ add = 100 has_game_rule = {{ rule = {P}path option = npt }} }}")

    reich_gate = (f"{reich_peace} {reich} = {{ has_government = fascism NOT = {{ ktits_ally_barred = yes }} }} "
                  f"is_subject = no is_in_faction = no NOR = {{ ktits_ally_barred = yes has_country_flag = {P}reich_wait }}")
    decision("npt_deals", "offer", "Предложить союз рейху", "Партия отправляет в Барбинсберг проект соглашения.", 0,
             done("reich_alliance") + " " + reich_gate,
             f"set_country_flag = {{ flag = {P}reich_wait days = 180 }} {reich} = {{ country_event = {{ id = {namespace}.6 }} }}", 180)
    decision("npt_deals", "revoke", "Отозвать мандат на союз", "После повторного отказа делегаты возвращают вопрос о первенстве на голосование.", 0,
             f"{done('reich_alliance')} NOT = {{ is_in_faction_with = {reich} }} check_variable = {{ var = {P}reich_rejections value = 2 compare = greater_than_or_equals }}",
             f"uncomplete_national_focus = {{ focus = {P}reich_alliance uncomplete_children = yes refund_political_power = no }}")
    target_peace = f"exists = yes NOR = {{ tag = {soy} has_war_with = {soy} }}"
    not_used = lambda key: f"NOT = {{ has_country_flag = {P + key} }}"
    decision("npt_deals", "propaganda", "Распространить идеи НПТ", "Партийные школы отправляют соседям свои учебники и газеты.", 45,
             done("reich_challenge") + " is_subject = no",
             f"FROM = {{ set_country_flag = {P}npt_contact add_popularity = {{ ideology = fascism popularity = 0.05 }} }}",
             repeat=120, target=f"{target_peace} is_subject = no is_neighbor_of = {soy} {not_used('npt_contact')} "
                                + either("has_government = democratic", "has_government = neutrality"))

    decision("red_deals", "equipment", "Отправить оборудование", "Складской резерв выделяет оружие для заводских советов за рубежом.", 30,
             "has_equipment = { infantry_equipment > 499 }",
             equipment("infantry_equipment_1", -500)
             + f" FROM = {{ set_country_flag = {P}received_rifles add_equipment_to_stockpile = {{ type = infantry_equipment_1 amount = 500 producer = {soy} }} }}",
             repeat=90, target=f"{target_peace} has_government = communism {not_used('received_rifles')}")
    decision("red_deals", "support", "Поддержать рабочие организации", "Бюро выделяет средства местным рабочим комитетам.", 40,
             done("revolution"), f"FROM = {{ set_country_flag = {P}received_support add_popularity = {{ ideology = communism popularity = 0.05 }} }}",
             repeat=90, target=f"{target_peace} is_subject = no {not_used('received_support')}")
    decision("red_deals", "invite", "Предложить революционное сотрудничество", "Бюро просит согласия на общий союз.", 25,
             f"{done('revolution')} is_subject = no NOT = {{ ktits_ally_barred = yes }} "
             "OR = { is_faction_leader = yes ktits_ally_can_found = yes }",
             f"FROM = {{ set_country_flag = {{ flag = {P}red_wait days = 180 }} country_event = {{ id = {namespace}.7 }} }}",
             repeat=180, target=f"{target_peace} is_subject = no has_government = communism is_in_faction = no NOR = {{ ktits_ally_barred = yes has_country_flag = {P}red_wait }}")
    decision("kaz_deals", "retry_oath", "Возобновить переговоры о присяге", "Посол снова привозит в Ставку текст присяги.", 25,
             f"{oath_gate} NOT = {{ has_country_flag = {P}oath_wait }}",
             f"set_country_flag = {{ flag = {P}oath_wait days = 180 }} {kaz} = {{ country_event = {{ id = {namespace}.2 }} }}", 180)
    decision("atomic_deals", "proclaim", "Утвердить эскалацию", "Дирекция одобряет применение штатных средств в текущей войне.", 50,
             f"{nuclear} has_country_flag = {P}escalation has_war_with = {sov} num_of_nukes > 0", "add_war_support = 0.05", ai="factor = 0")
    write(mod, f"common/decisions/{P}policy.txt", "\n".join(
        f"{P + key} = {{\n" + "\n".join(values) + "\n}" for key, values in decisions.items()) + "\n")

    spirits = {
        "peaceful": ("Привычка к мирной жизни", "Заводы полны заказов, но повестки редко доходят до дверей обывателей.",
                     "industrial_capacity_factory = 0.05 conscription_factor = -0.25 surrender_limit = -0.25"),
        "contracts": ("Договорная служба", "В кадровых частях служат профессионалы по собственному выбору.",
                      "industrial_capacity_factory = 0.05 conscription_factor = -0.15"),
        "civil_program": ("Соевая демократия", "Палата предпочитает непрерывную работу городских мастерских.", "production_speed_industrial_complex_factor = 0.05 stability_factor = 0.03"),
        "npt_regime": ("Заказы НПТ", "Комитет перенаправляет заказы на армейские склады.", "industrial_capacity_factory = 0.05 war_support_factor = 0.05"),
        "npt_success": ("Единый съезд НПТ", "Партийные инструкторы проводят один и тот же курс подготовки на всех заводах.", "industrial_capacity_factory = 0.05"),
        "red_regime": ("Заводские советы", "Комитеты ведут учёт смен и промышленного резерва.", "industrial_capacity_factory = 0.05 mobilization_speed = 0.10"),
        "kaz_regime": ("Присяга Ставке", "Служащие меняют распорядок совещаний по указу наместника.", "industrial_capacity_factory = -0.05 stability_factor = 0.05"),
        "tech_regime": ("Чрезвычайная дирекция", "Лабораторные комиссии утверждают большую часть государственных расходов.", "research_speed_factor = 0.05 political_power_factor = -0.05"),
        "atomic_labs": ("Атомный проект", "Лаборатории ведут общий журнал опытов и расходов.", "sp_nuclear_bomb_speed_factor = 0.15"),
        "nuclear_labs": ("Поздняя атомная программа", "Совет инженеров распределяет оборудование между лабораториями.", "sp_thermo_nuclear_bomb_speed_factor = 0.15 research_speed_factor = 0.02"),
        "ocean_watch": ("Океанский дозор", "Корабли дозора держат связь с портовыми станциями.", "naval_coordination = 0.05"),
        "convoy_service": ("Графики заморских конвоев", "Корабли выходят на смену по общему расписанию.", "naval_coordination = 0.05"),
        "cadre_training": ("Кадровые инструкторы", "Постоянные роты делятся инструкторами с гарнизонами.", "training_time_army_factor = -0.05"),
        "air_watch": ("Аэродромный дозор", "Дежурные смены заранее распределены по береговым аэродромам.", "air_detection = 0.05"),
        "low": ("Мирная смета", "Большинство депутатов выделяет средства на гражданские заказы.", "production_speed_arms_factory_factor = -0.05"),
        "medium": ("Ограниченная оборона", "Палата соглашается пополнить гарнизоны и запасы.", "production_speed_arms_factory_factor = -0.03"),
        "high": ("Оборонный мандат", "Палата даёт военным право развернуть резерв при обороне.", "mobilization_speed = 0.05"),
    }
    ideas = []
    for key, (title, desc, modifier) in spirits.items():
        fid = P + key
        loc[fid], loc[fid + "_desc"] = title, desc
        ideas.append(f"{fid} = {{ picture = generic_political_support allowed = {{ always = no }} modifier = {{ {modifier} }} }}")
    write(mod, f"common/ideas/{P}spirits.txt", "ideas = { country = {\n" + "\n".join(ideas) + "\n} }\n")
    create_events(mod, loc, tags, oath_gate, kaz_cap, reich_gate)
    leaders = {**LEADERS, "kaz_ruler": ("Священный-Архо-Казуал", "casuality_ideology")}
    character_rows = []
    recruits = []
    for key, (name, ideology) in leaders.items():
        fid = P + key
        loc[fid] = name
        character_rows.append(f"{fid} = {{ name = {fid} country_leader = {{ ideology = {ideology} traits = {{ }} }} }}")
        recruits.append(f"recruit_character = {fid}")
    write(mod, f"common/characters/{P}leaders.txt", "characters = {\n" + "\n".join(character_rows) + "\n}\n")
    history, = (mod / "history/countries").glob(f"{soy} - *.txt")
    mark = "# KTITS SOY LEADERS"
    body = history.read_text(encoding="utf-8-sig")
    body = re.sub(rf"(?m)^{mark}\n(?:recruit_character = {P}\w+\n?)+", "", body)
    history.write_text(body.rstrip() + f"\n\n{mark}\n" + "\n".join(recruits) + "\n", encoding="utf-8")
    titles = dict(zip(PATHS, ("Соевая демократия", "НПТ у руля", "Троцкистский коммунизм", "Императорский Казуальный путь", "Z-Технократия")))
    loc[P + "path"] = "Политический путь Соевой Республики"
    rows = []
    for key, title in titles.items():
        fid = P + "rule_" + key
        loc[fid], loc[fid + "_desc"] = title, f"ИИ выбирает путь «{title}»."
        rows.append(f"option = {{ name = {key} text = {fid} desc = {fid}_desc {'default = yes' if key == 'dem' else ''} }}")
    write(mod, f"common/game_rules/{P}path.txt", f"{P}path = {{ name = {P}path group = RULE_GROUP_AI_BEHAVIOR\n" + "\n".join(rows) + "\n}\n")
    for language in ("russian", "english"):
        L.write_yml(mod / f"localisation/{language}/{P}l_{language}.yml", language,
                    [(key, value if language == "russian" else L.translit(value)) for key, value in loc.items()])

def create_events(mod, loc, tags, oath_gate, kaz_cap, reich_gate):
    soy, reich, kaz, sov, musi = (tags[key] for key in ("SOY", "TMR", "CSL", "SVS", "MUS"))
    namespace = P + "events"
    events = []

    def event(number, title, desc, options, trigger=""):
        eid = f"{namespace}.{number}"
        loc[eid + ".t"], loc[eid + ".d"] = title, desc
        body = [f"id = {eid}", f"title = {eid}.t", f"desc = {eid}.d", "is_triggered_only = yes"]
        if trigger:
            body.append(block("trigger", trigger))
        for index, (text, weight, reward) in enumerate(options):
            key = f"{eid}.{chr(97 + index)}"
            loc[key] = text
            body.append(block("option", f"name = {key} ai_chance = {{ factor = {weight} }} {reward}"))
        events.append("country_event = {\n    " + "\n    ".join(body) + "\n}")

    event(1, "Заседание с рафом",
          "На заседании в Поридж-Сити подают бабановый раф. Заводские заказы заполнены на месяцы, но в военной смете опять пустуют строки пополнения. Ефимов просит палату решить, сколько республика готова платить за свою безопасность.",
          (("Открыть заседание", 100, ""),))
    oath_check = block(soy, oath_gate)
    wait = f"set_country_flag = {{ flag = {P}oath_wait days = 180 }}"
    oath_effect = (f"puppet = {soy} " + block(soy,
                   f"set_politics = {{ ruling_party = casuality elections_allowed = no }} "
                   f"promote_character = {{ character = {P}kaz_chair ideology = casuality_ideology }} "
                   f"remove_ideas = {P}peaceful remove_ideas = {P}contracts add_ideas = {P}kaz_regime {P}update = yes"))
    event(2, "Присяга Соевой Республики", "Соевые послы привезли присягу и ждут, примет ли её Священный-Архо-Казуал.",
          (("Оставить просьбу без движения", 20, block(soy, wait)),
           ("Принять присягу", 80, when(oath_check, oath_effect))), oath_check)
    succession = f"{soy} = {{ is_subject_of = {kaz} has_government = casuality }} ktits_is_kazualia = yes"
    claim_war = f"add_state_claim = {kaz_cap} create_wargoal = {{ type = take_claimed_state target = {kaz} generator = {{ {kaz_cap} }} }}"
    event(3, "Последнее заседание Ставки",
          "Правитель погиб, а советники впервые открыли книгу престолонаследия до конца заседания. Послы Поридж-Сити требуют признать их наместника.",
          (("Признать наследника", 65, when(succession,
             f"kill_country_leader = yes end_puppet = {soy} {soy} = {{ set_country_flag = {P}accepted_throne }}")),
           ("Оспорить престол", 35, when(succession,
             f"kill_country_leader = yes end_puppet = {soy} {soy} = {{ set_country_flag = {P}contested_throne {claim_war} }}"))),
          succession)
    event(4, "Советский кризис", "Дирекция рассматривает применение новой программы в противостоянии с Советским Союзом.",
          (("Сохранить сдерживание", 80, "add_stability = 0.02"),
           ("Одобрить эскалацию", 20, f"set_country_flag = {P}escalation")))
    both_peace = f"{soy} = {{ exists = yes NOT = {{ has_war_with = {musi} }} }}"
    event(5, "Портовый договор", "Соевая делегация предлагает согласовать порядок заходов и уведомлений для торговых судов.",
          (("Оставить прежний порядок", 20, ""),
           ("Принять договор", 80, when(both_peace,
             f"add_political_power = 25 add_opinion_modifier = {{ target = {soy} modifier = {P}ties }} "
             f"{soy} = {{ add_political_power = 25 add_opinion_modifier = {{ target = {musi} modifier = {P}ties }} }}"))), both_peace)
    reich_reply = f"has_government = fascism is_subject = no {soy} = {{ has_government = fascism {reich_gate.replace(' has_country_flag = ' + P + 'reich_wait', '')} }}"
    join = when("ktits_ally_can_found = yes", f"create_faction_from_template = ktits_alliance_template add_to_faction = {soy}") + " " + block(
        "else_if", f"limit = {{ is_faction_leader = yes }} add_to_faction = {soy}")
    event(6, "Две школы НПТ", "Барбинсберг получил проект договора от партийных школ Поридж-Сити.",
          (("Отклонить предложение", 20, block(soy, f"add_to_variable = {{ var = {P}reich_rejections value = 1 }}")),
           ("Принять союз", 80, when(reich_reply, join + f" add_opinion_modifier = {{ target = {soy} modifier = {P}ties }} "
             f"{soy} = {{ add_opinion_modifier = {{ target = {reich} modifier = {P}ties }} }}"))),
          reich_reply + " " + either("is_faction_leader = yes", "ktits_ally_can_found = yes"))
    red_target = (f"has_government = communism is_subject = no is_in_faction = no "
                  f"NOR = {{ ktits_ally_barred = yes has_war_with = {soy} }}")
    red_leader = f"has_government = communism is_subject = no NOT = {{ ktits_ally_barred = yes }} "
    red_leader += either("is_faction_leader = yes", "ktits_ally_can_found = yes")
    event(7, "Предложение зарубежных советов", "Посланники Поридж-Сити спрашивают, готово ли правительство вступить в общий революционный союз.",
          (("Отклонить предложение", 20, ""),
           ("Согласиться", 80, when(red_target + f" {soy} = {{ {red_leader} }}",
              f"{soy} = {{ {when('ktits_ally_can_found = yes', 'create_faction_from_template = ktits_alliance_template')} add_to_faction = ROOT }}"))),
          red_target + f" {soy} = {{ {red_leader} }}")
    write(mod, f"events/{P}events.txt", f"add_namespace = {namespace}\n\n" + "\n\n".join(events) + "\n")
    loc[P + "ties"] = "Договорённость с Поридж-Сити"
    write(mod, f"common/opinion_modifiers/{P}ties.txt",
          f"opinion_modifiers = {{ {P}ties = {{ value = 20 months = 12 }} }}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mod", type=Path, default=Path(L.DEFAULT_MOD))
    build(parser.parse_args().mod)
