"""Generate Tyamov's private focus branches and their political machinery."""
import argparse
import re
from pathlib import Path

import lore_data as L
from make_dmitrov import block, either, when
from make_regional_focuses import convoys, write
from tyamov_political_expansion import POLITICAL
import make_tyamstadts

P = "ktits_tmr_"
BEGIN, END = "# BEGIN KTITS TMR FOCUSES", "# END KTITS TMR FOCUSES"
DOC = "Tyamov-Reich-Focus-Tree.md"
UNREST, PARTY, BALANCE = (P + key for key in ("unrest", "npt", "union_balance"))
ROUTES = ("world", "republic", "imperium", "equal")
FILTERS = {
    "world": ("Всемирный рейх", "war_support_icon.dds"),
    "republic": ("Тямовская республика", "stability_icon.dds"),
    "imperium": ("Империумский союз", "autonomy_icon.dds"),
    "equal": ("Коммунизм по Хрущёву", "congress_icon.dds"),
    "foreign": ("Внешняя дипломатия", "territory_icon.dds"),
}


def flag(key):
    return f"has_country_flag = {P + key}"


def done(key):
    return f"has_completed_focus = {P + key}"


def mark(key):
    return f"set_country_flag = {P + key}"


def no(*conditions):
    return block("NOR", " ".join(conditions))


def minimum(var, amount):
    return block("check_variable", f"var = {var} value = {amount} compare = greater_than_or_equals")


def change(var, amount):
    return (block("add_to_variable", f"var = {var} value = {amount}")
            + " " + block("clamp_variable", f"var = {var} min = 0 max = 100"))


def equipment(kind, amount):
    return block("add_equipment_to_stockpile", f"type = {kind} amount = {amount} producer = ROOT")


def bonus(key, category):
    return block("add_tech_bonus", f"name = {P + key} bonus = 0.5 uses = 1 category = {category}")


def build(mod):
    mod = Path(mod)
    info = L.load_mod(mod)
    tags = {lore: tag for tag, lore in info["tag2lore"].items()}
    reich, soy, fdp, kaz = (tags[key] for key in ("TMR", "SOY", "FDP", "CSL"))
    sov = tags["SVS"]
    democratic = "has_government = democratic"
    fascist = "has_government = fascism"
    neutral = "has_government = neutrality"
    red = "has_government = communism"
    independent = "is_subject = no"
    has_union = f"{flag('union')} {kaz} = {{ is_subject_of = {reich} }}"
    clean_war = lambda target: (f"country_exists = {target} {target} = {{ is_subject = no }} is_subject = no "
                                f"NOR = {{ has_war_with = {target} is_in_faction_with = {target} has_truce_with = {target} "
                                f"has_non_aggression_pact_with = {target} has_wargoal_against = {target} }}")
    can_marry = f"country_exists = {kaz} {kaz} = {{ is_subject = no ktits_is_kazualia = yes }} {clean_war(kaz)}"
    capital = "capital_scope = { is_owned_and_controlled_by = ROOT }"
    coast = "is_owned_and_controlled_by = ROOT is_core_of = ROOT is_coastal = yes"
    coastal = block("any_owned_state", coast)
    civil = f"{flag('civil_active')} has_civil_war = yes"
    ruler = f"{fascist} {no(flag('republic_won'), flag('red_regime'))}"
    loc = {}
    rows = []
    sections = {}
    filter_by_section = {"Всемирный рейх": "world", "Тямовская республика": "republic",
                         "Империумский союз": "imperium", "Коммунизм по Хрущёву": "equal",
                         "Внешняя дипломатия": "foreign"}

    def develop(kind, amount=1, on_coast=False):
        shared = f"add_extra_state_shared_building_slots = {amount} " if kind in {"industrial_complex", "arms_factory", "dockyard"} else ""
        effect = shared + block("add_building_construction", f"type = {kind} level = {amount} instant_build = yes")
        return (block("random_owned_controlled_state", block("limit", coast) + " " + effect) if on_coast
                else block("capital_scope", when("is_owned_and_controlled_by = ROOT", effect)))

    def idea(key):
        return f"add_ideas = {P + key}"

    def fire(number, target=None):
        effect = block("country_event", f"id = {P}events.{number}")
        return block(target, effect) if target else effect

    def focus(section, key, title, days, desc, summary, reward, x, y, parent=None, gate="", exclusive=(), icon="political_pressure"):
        fid = P + key
        loc[fid], loc[fid + "_desc"] = title, desc
        fields = [f"id = {fid}", f"icon = GFX_goal_generic_{icon}", f"x = {x}", f"y = {y}", f"cost = {days // 7}"]
        filter_key = key if key in ROUTES else filter_by_section.get(section)
        if filter_key:
            fields.append(f"search_filters = {{ FOCUS_FILTER_POLITICAL FOCUS_FILTER_KTITS_TMR_{filter_key.upper()} }}")
        fields.append(block("prerequisite", f"focus = {P + parent}") if parent else block("allow_branch", f"original_tag = {reich}"))
        if gate:
            fields += [block("available", gate), "cancel_if_invalid = yes", "continue_if_invalid = no"]
        if exclusive:
            fields.append(block("mutually_exclusive", " ".join(f"focus = {P + rival}" for rival in exclusive)))
        if key in {"deputies", "soy"}:
            target = fdp if key == "deputies" else soy
            fields.append(block("bypass", either(f"NOT = {{ country_exists = {target} }}", f"has_war_with = {target}")))
        ai = "factor = 12"
        if key == "edict":
            ai = "factor = 1000"
        if key in ROUTES:
            chosen = block("has_game_rule", f"rule = {P}path option = {key}")
            others = either(*(block("has_game_rule", f"rule = {P}path option = {other}") for other in ROUTES if other != key))
            ai = f"factor = {70 if key == 'world' else 20} modifier = {{ factor = 0 {others} }} modifier = {{ factor = 25 {chosen} }}"
        fields += [block("completion_reward", reward), block("ai_will_do", ai)]
        rows.append("\tfocus = {\n\t\t" + "\n\t\t".join(fields) + "\n\t}")
        sections.setdefault(section, []).append((key, title, days, desc, summary, parent, exclusive))

    def chain(section, parent, x, y, entries, icon="political_pressure"):
        for offset, (key, title, days, desc, summary, reward, gate) in enumerate(entries):
            focus(section, key, title, days, desc, summary, reward, x, y + offset, parent, gate, icon=icon)
            parent = key

    routes = "Правление и политические пути"
    focus(routes, "edict", "Указ из Барбинсберга", 35, "Ахтямов созывает командиров и партийных секретарей к утреннему докладу.",
          "+50 ПВ", "add_political_power = 50", 120, 7)
    choices = (
        ("world", "Доктрина Всемирного рейха", 106, "Партия принимает курс на расширение власти Ахтямова.", "+10 влияния НПТ", change(PARTY, 10)),
        ("republic", "Партийный переворот", 115, "Секретари НПТ отстраняют Ахтямова. Сторонники вождя требуют вернуть ему власть.",
         "Начинает гражданскую войну", f"{P}start_civil = yes"),
        ("imperium", "Империумский проект", 126, "Делегация готовит брачное предложение Священному-Архо-Казуалу.",
         "+40 ПВ", "add_political_power = 40"),
        ("equal", "Пересмотреть ведомости собственности", 136, "Ахтямов поручает переписать заводы и склады на единое ведомство.",
         "+10 п. п. популярности коммунизма; +0,10 в день до прихода к власти или 1095 дней", "add_popularity = { ideology = communism popularity = 0.10 } add_timed_idea = { idea = ktits_tmr_red_support days = 1095 }"),
    )
    for key, title, x, desc, summary, reward in choices:
        focus(routes, key, title, 35, desc, summary, reward, x, 8, "edict", ruler + " has_civil_war = no has_war = no",
              tuple(other for other in ROUTES if other != key))
    campaigns = "Всемирный рейх"
    chain(campaigns, "world", 106, 9, (
        ("world_cadres", "Кадры НПТ", 35, "Партийные школы составляют списки инструкторов.", "+10 влияния НПТ и 25 ПВ",
         change(PARTY, 10) + " add_political_power = 25", ruler),
        ("world_press", "Зарубежные отделения НПТ", 35, "Отделения принимают письма из соседних стран.", "Открывает распространение влияния НПТ",
         "add_political_power = 35", ruler),
        ("deputies", "Требования к Федерации Депутатов", 70, "Пограничному штабу передают требования к восточным соседям.",
         "Цель аннексии Федерации Депутатов", f"create_wargoal = {{ type = annex_everything target = {fdp} }}", ruler + " " + clean_war(fdp)),
        ("soy", "Давление на Поридж-Сити", 70, "Партия требует от Соевой Республики уступок на материке.",
         "Цель аннексии Соевой Республики", f"create_wargoal = {{ type = annex_everything target = {soy} }}", ruler + " " + clean_war(soy)),
        ("world_congress", "Международный съезд НПТ", 70, "Представители отделений собираются обсуждать следующий этап кампании.",
         "+10 влияния НПТ, цели против независимых соседей через решения", change(PARTY, 10), ruler + " " + minimum(PARTY, 50)),
    ))
    republic = "Тямовская республика"
    won = flag("republic_won") + f" {neutral}"
    chain(republic, "republic", 115, 9, (
        ("recognize", "Спор за республику", 35, "После победы бывшие штабы пересчитывают вклад в войну.",
         "+40 ПВ, требуется победа Ахтямова", "add_political_power = 40", won),
        ("cattle", "Вложения в племенные фермы", 35, "Президент отдаёт приоритет хозяйствам, поставляющим скот и фураж.",
         "+1 гражданская фабрика в столице", develop("industrial_complex"), won + " " + capital),
        ("cattle_army", "Подвоз фуража в армию", 35, "Округа согласуют армейские заказы с поставщиками корма.",
         "Дух с −5% расхода снабжения", idea("cattle_supply"), won),
        ("cattle_refit", "Машины для ферм и обозов", 70, "Мастерские собирают транспорт для хозяйств и полевых складов.",
         "150 грузовиков и бонус +50% к промышленности", equipment("motorized_equipment_1", 150) + " " + bonus("cattle", "industry"), won),
    ))
    focus(republic, "sovereign", "Суверенная республика", 35, "Кабинет оставляет окончательное решение о смете за Барбинсбергом.",
          "+50 ПВ и 5 п. п. стабильности", "add_political_power = 50 add_stability = 0.05", 115, 13, "cattle_refit", won + " is_subject = no")
    focus(republic, "submission", "Принять надзор покровителя", 35, "Кабинет соглашается вести отчётность перед бывшими союзниками.",
          "−5% шкалы автономии", "add_autonomy_ratio = { value = -0.05 }", 112, 13, "cattle_refit",
          won + " is_subject = yes", ("resistance",))
    focus(republic, "resistance", "Добиваться самостоятельности", 35, "Республиканские собрания поручают кабинету добиться пересмотра статуса.",
          "+15% шкалы автономии", "add_autonomy_ratio = { value = 0.15 }", 118, 13, "cattle_refit", won + " is_subject = yes", ("submission",))
    focus(republic, "independence", "Требование суверенитета", 35, "Правительство предлагает бывшему покровителю признать республику.",
          "Событие сюзерена о согласии или отказе", f"overlord = {{ {fire(5)} }}", 118, 14, "resistance", won + " is_subject = yes has_war = no")

    imperial = "Империумский союз"
    chain(imperial, "imperium", 126, 9, (
        ("proposal", "Предложение Священному-Архо-Казуалу", 35, "Послы прибывают в Ставку с проектом общей короны.",
         "Событие согласия или отказа", fire(3, kaz), ruler + " " + can_marry),
    ))
    focus(imperial, "union", "Провозгласить Империумский союз", 35, "Две канцелярии распределяют обязанности при общем дворе.",
          "Открывает борьбу за власть", "add_political_power = 50", 124, 10, "proposal", has_union)
    focus(imperial, "revenge", "Война за отвергнутый союз", 35, "Ахтямов поручает командованию использовать полученное оправдание.",
          "+5 п. п. поддержки войны, цель уже выдана при отказе", "add_war_support = 0.05", 128, 10, "proposal", flag("marriage_refused"))
    focus(imperial, "imperial_npt", "Партийный порядок общего двора", 35, "Канцелярия передаёт распорядок съезда ведомствам Ахтямова.",
          "+10 влияния НПТ, власть сдвигается к Рейху", change(PARTY, 10) + " " + change(BALANCE, 15), 122, 11, "union", has_union, ("imperial_kaz",))
    focus(imperial, "imperial_kaz", "Обряды двух канцелярий", 35, "Представители Ставки добиваются места в утверждённом порядке заседаний.",
          "+5 Казуальности, власть сдвигается к Ставке", f"{P}casual = yes " + change(BALANCE, -15), 126, 11, "union", has_union, ("imperial_npt",))
    focus(imperial, "imperial_reach", "Посольства общего двора", 35, "Двор отправляет послов с партийными и казуальными обращениями.",
          "Открывает смешанные кампании влияния", "add_political_power = 40", 124, 12, "union", has_union)

    communist = "Коммунизм по Хрущёву"
    chain(communist, "equal", 136, 9, (
        ("equal_rule", "Единая ведомость Ахтямова", 70, "Полномочия владельцев переходят к новому исполнительному совету.",
         "Коммунистическая власть, дух уравниловки", f"{P}red_turn = yes", ruler),
        ("seize", "Национализировать заводы", 35, "Заводы переводят счета в одно государственное ведомство.",
         "+2 гражданские фабрики в столице", develop("industrial_complex", 2), red + " " + capital),
        ("distribution", "Общая норма выдачи", 35, "Распорядители получают одинаковые нормы на всех складах.",
         "+5 п. п. стабильности и 60 ПВ", "add_stability = 0.05 add_political_power = 60", red),
        ("true_red", "Единственный настоящий коммунизм", 70, "Ахтямов объявляет соперничающие правительства нарушителями нового порядка.",
         "Открывает цели против независимых коммунистических стран", mark("red_campaign"), red),
        ("planned_army", "Объединённые склады армии", 35, "Штабы сводят нормы армейских запасов по округам.",
         "600 пехотного снаряжения и 15 опыта армии", equipment("infantry_equipment_1", 600) + " army_experience = 15", red),
    ))
    route_sections = {"world": campaigns, "republic": republic, "imperium": imperial, "equal": communist}
    for route, group in POLITICAL.items():
        existing = 1 + len(sections[route_sections[route]])
        assert len(group) == existing, (route, len(group), existing)
    route_gates = {"ruler": ruler, "won": won, "independent": won + " is_subject = no",
                   "union": has_union, "refused": flag("marriage_refused"), "red": red}
    rewards = {
        "pp": ("+35 ПВ", "add_political_power = 35"),
        "stab": ("+2 п. п. стабильности", "add_stability = 0.02"),
        "war": ("+3 п. п. поддержки войны", "add_war_support = 0.03"),
        "army": ("+10 опыта армии", "army_experience = 10"),
        "party": ("+5 влияния НПТ", change(PARTY, 5)),
        "balance": ("Баланс двора +5 к Рейху", change(BALANCE, 5)),
        "infra": ("+1 инфраструктура в столице", develop("infrastructure")),
        "research": ("Бонус +50% к промышленности", bonus("equal_standards", "industry")),
    }
    for route, group in POLITICAL.items():
        for key, parent, x, y, title, desc, reward_key, gate_key in group:
            summary, reward = rewards[reward_key]
            gate = route_gates[gate_key] + (" " + capital if reward_key == "infra" else "")
            focus(route_sections[route], key, title, 35, desc, summary, reward, x, y, parent, gate)
    foreign = "Внешняя дипломатия"
    focus(foreign, "foreign", "Ведомство внешних дел", 35, "Дипломаты Рейха готовят доклад об отношениях с соседними странами.",
          "+35 ПВ; открывает дипломатический выбор", "add_political_power = 35", 176, 7)
    focus(foreign, "foreign_peace", "Мирное сосуществование", 70, "Послы предлагают соседям решать разногласия за столом переговоров.",
          "+3 п. п. стабильности", "add_stability = 0.03", 172, 8, "foreign", exclusive=("foreign_expansion",))
    focus(foreign, "foreign_expansion", "Курс присоединения", 70, "Правительство готовит планы присоединения и послевоенного управления.",
          "Открывает цели войны и послевоенные администрации", "add_war_support = 0.03", 180, 8, "foreign", exclusive=("foreign_peace",))
    focus(foreign, "foreign_contacts", "Переговоры с соседями", 35, "Пограничные делегации согласуют встречи и порядок обмена.",
          "+50 ПВ", "add_political_power = 50", 172, 9, "foreign_peace")
    for key, title, desc, target, x in (
        ("foreign_soy", "Требования к Соевой", "Послы Рейха передают Поридж-Сити требования о присоединении.", soy, 176),
        ("foreign_fdp", "Требования к Федерации", "Дипломаты представляют Федерации требования Барбинсберга.", fdp, 180),
        ("foreign_sov", "Требования к Союзу", "Канцелярия передаёт Советскому Союзу требования Рейха.", sov, 184),
    ):
        focus(foreign, key, title, 70, desc, "Цель войны на аннексию", f"create_wargoal = {{ type = annex_everything target = {target} }}",
              x, 9, "foreign_expansion", clean_war(target))
    for key, title, desc, target, x, summary in (
        ("foreign_soy_division", "Раздел Соевой Республики", "Ведомства готовят отдельные администрации для соевых областей.", soy, 176,
         "Открывает решение разделить подконтрольную Соевую на марионетки"),
        ("foreign_fdp_admin", "Тямштадт Федерации", "Рейх готовит управление территориями Федерации Депутатов.", fdp, 180,
         "Открывает администрацию Федерации Депутатов"),
        ("foreign_sov_admin", "Тямштадты Союза", "Ведомства распределяют советские территории между оккупационными округами.", sov, 184,
         "Открывает администрации на советских территориях"),
    ):
        focus(foreign, key, title, 70, desc, summary, "add_political_power = 25",
              x, 10, "foreign_expansion", flag("cap_" + target))
    for key, (title, _) in FILTERS.items():
        loc["FOCUS_FILTER_KTITS_TMR_" + key.upper()] = title
    write(mod, "interface/ktits_tmr_focus_filters.gfx", "spriteTypes = {\n" + "".join(
        f' spriteType = {{ name = "GFX_FOCUS_FILTER_KTITS_TMR_{key.upper()}" textureFile = "gfx/interface/focusview/filter/{texture}" }}\n'
        for key, (_, texture) in FILTERS.items()) + "}\n")
    economy = "Промышленность и образование"
    focus(economy, "industry", "Промышленная перепись Барбинсберга", 35, "Инженеры сверяют станки и заказы крупных городов.",
          "+35 ПВ", "add_political_power = 35", 148, 7, icon="production")
    chain(economy, "industry", 146, 8, (
        ("rhine", "Грузы Рейнау", 35, "Станции согласуют сроки погрузки металла и угля.",
         "+1 инфраструктура в столице", develop("infrastructure"), capital),
        ("cologne", "Заказы мастерским Кёльнбурга", 70, "Мастерские получают средства на гражданское оборудование.",
         "+1 гражданская фабрика в столичном округе", develop("industrial_complex"), capital),
        ("dresden", "Дрезденвальдский промышленный стандарт", 35, "Заводы принимают общие требования к серийным деталям.",
         "Бонус +50% к промышленности", bonus("dresden", "industry"), ""),
    ), "production")
    chain(economy, "industry", 150, 8, (
        ("schools", "Окружные инженерные школы", 35, "Студенты проходят практику у начальников заводских смен.",
         "5 тыс. своих специалистов", "add_to_variable = { var = ktits_spec_own value = 5 } ktits_education_update = yes", ""),
        ("munich", "Мюнхенштадтские лаборатории", 70, "Научные кафедры делят между собой оборудование для опытов.",
         "+1 исследовательский слот", "add_research_slot = 1", ""),
        ("arsenals", "Резерв крупных арсеналов", 70, "Командиры размещают дополнительные заказы на заводах.",
         "+2 военных завода в столице", develop("arms_factory", 2), capital),
    ), "production")
    forces = "Армия, авиация и флот"
    focus(forces, "forces", "Смотр гарнизонов", 35, "Штабы сверяют местные списки вооружения и подготовки.",
          "+15 опыта армии", "army_experience = 15", 162, 7, icon="defence")
    chain(forces, "forces", 158, 8, (
        ("infantry", "Школы окружных инструкторов", 35, "Сержанты учат пополнение работе в штатных частях.",
         "Бонус +50% к пехотному оружию", bonus("infantry", "infantry_weapons"), ""),
        ("engineers", "Подвижные ремонтные расчёты", 35, "Мастерские комплектуют наборы для полевого ремонта.",
         "250 вспомогательного снаряжения и 10 опыта армии", equipment("support_equipment_1", 250) + " army_experience = 10", ""),
        ("reserves", "Окружной резерв командования", 35, "Командиры закрепляют кадровые резервы за учебными ротами.",
         "+3000 людских ресурсов", "add_manpower = 3000", ""),
    ), "defence")
    chain(forces, "forces", 162, 8, (
        ("pilots", "Школа аэродромных смен", 35, "Лётные инструкторы готовят сменные экипажи.",
         "+15 опыта авиации", "air_experience = 15", ""),
        ("interceptors", "Дежурные истребители", 70, "Аэродромы согласуют порядок перехвата и ремонта.",
         "Бонус +50% к лёгким истребителям", bonus("light_fighter", "light_fighter"), ""),
    ), "defence")
    chain(forces, "forces", 166, 8, (
        ("hamburg", "Верфи Гамбургсхафена", 70, "Морские мастерские получают корабельные заказы от штаба.",
         "+1 верфь в собственном прибрежном штате", develop("dockyard", on_coast=True), coastal),
        ("escort", "Эскорт океанских перевозок", 35, "Капитаны согласуют смены военных кораблей и торговых судов.",
         "+15 опыта флота и 25 конвоев", "navy_experience = 15 " + convoys(25), ""),
        ("shipyards", "Резерв морского машиностроения", 70, "Верфи выделяют мастерские для ремонта корабельных машин.",
         "Бонус +50% к эсминцам", bonus("destroyer", "mio_cat_tech_all_destroyer_and_modules"), ""),
    ), "defence")
    tree = mod / "common/national_focus/generic.txt"
    original = tree.read_text(encoding="utf-8-sig")
    content = "\n".join((BEGIN, *rows, END, ""))
    updated, count = re.subn(rf"(?ms)^{BEGIN}\n.*?^{END}\n", lambda _: content, original, count=1)
    if not count:
        end = original.rindex("}")
        updated = original[:end] + content + original[end:]
    tree.write_text(updated, encoding="utf-8", newline="\n")
    make_tyamstadts.build(mod, info, tags, loc)
    mechanics(mod, loc, tags, ruler, has_union, can_marry, civil, fire)
    print(f"Tyamov Reich: {len(rows)} national focuses and four political courses")
    return sections

def mechanics(mod, loc, tags, ruler, has_union, can_marry, civil, fire):
    reich, kaz = tags["TMR"], tags["CSL"]
    role = P + "civil_leader"
    government = f"promote_character = {{ character = {role} ideology = despotism }}"
    rule = P + "path"
    reb = f"event_target:{P}party_revolt"
    benefactor = f"event_target:{P}benefactor"
    participation, best = P + "participation", P + "highest_participation"
    republic_leader = f"tag = {reich} has_government = neutrality {flag('civil_active')}"
    party_victor = (f"original_tag = {reich} has_government = fascism FROM = {{ original_tag = {reich} "
                    f"{flag('civil_active')} }}")
    start_civil = (f"{mark('civil_active')} set_politics = {{ ruling_party = neutrality elections_allowed = no }} {government} "
                   f"start_civil_war = {{ ideology = fascism ruling_party = neutrality size = 0.45 keep_political_leader = yes "
                   f"save_global_event_target_as = {P}party_revolt }}")
    sample_score = "\n".join(
        block("if" if score == 100 else "else_if",
              f"limit = {{ any_war_participation > {(score - 1) / 100:.2f} }} set_variable = {{ var = {participation} value = {score} }}")
        for score in range(100, 0, -1))
    track = f"""
    set_variable = {{ var = {best} value = 0 }}
    clr_country_flag = {P}self_forty
    {when("any_war_participation > 0.40", mark("self_forty"))}
    every_other_country = {{
        limit = {{ {flag('civil_helper')} has_war_with = {reb} }}
        set_variable = {{ var = {participation} value = 0 }}
        {sample_score}
        if = {{
            limit = {{ check_variable = {{ var = {participation} value = PREV.{best} compare = greater_than }} }}
            save_global_event_target_as = {P}benefactor
            PREV = {{ set_variable = {{ var = {best} value = {participation} }} }}
        }}
    }}
"""
    civil_won = (
        f"clr_country_flag = {P}civil_active {mark('republic_won')} remove_ideas = {P}madness "
        f"set_cosmetic_tag = {P}republic_name add_stability = 0.05 "
        + when(no(done("republic")), f"complete_national_focus = {P}republic") + " "
        + when(f"{no(flag('self_forty'))} {minimum(best, 1)} country_exists = {benefactor}",
               f"{benefactor} = {{ puppet = {reich} }}") + f" {fire(4)}")
    npt_tiers = (
        when(f"{ruler} {minimum(PARTY, 65)} {no('has_idea = ' + P + 'party_power')}", f"add_ideas = {P}party_power")
        + " " + block("else_if",
             f"limit = {{ has_idea = {P}party_power {either(no(minimum(PARTY, 65)), 'NOT = { has_government = fascism }')} }} remove_ideas = {P}party_power"))
    union_tiers = (
        f"remove_ideas = {P}union_reich remove_ideas = {P}union_kaz "
        + when(f"{has_union} {minimum(BALANCE, 65)}", f"add_ideas = {P}union_reich")
        + " " + block("else_if", f"limit = {{ {has_union} {no(minimum(BALANCE, 36))} }} add_ideas = {P}union_kaz"))
    effects = f"""
{P}startup = {{
    if = {{
        limit = {{ NOT = {{ {flag('init')} }} }}
        {mark('init')}
        set_variable = {{ var = {UNREST} value = 35 }}
        set_variable = {{ var = {PARTY} value = 30 }}
        add_ideas = {P}madness
        {fire(1)}
    }}
}}
{P}start_civil = {{ {when(f'{ruler} {no(flag("civil_active"))} has_civil_war = no', start_civil)} }}
{P}war_score = {{ {track} }}
{P}civil_won = {{ {civil_won} }}
{P}red_turn = {{
    {mark('red_regime')}
    set_politics = {{ ruling_party = communism elections_allowed = no }}
    promote_character = {{ character = {P}red_leader ideology = marxism }}
    remove_ideas = {P}madness
    remove_ideas = {P}party_power
    remove_ideas = {P}red_support
    add_ideas = {P}equal_order
}}
{P}casual = {{
    add_to_variable = {{ var = ktits_casuality value = 5 }}
    clamp_variable = {{ var = ktits_casuality min = 0 max = 100 }}
    ktits_casuality_update = yes
}}
{P}union_update = {{ {union_tiers} }}
{P}monthly = {{
    {P}startup = yes
    {when(ruler, change(UNREST, 2) + " " + when("has_war = yes", change(UNREST, 1)))}
    {when(ruler + " " + minimum(UNREST, 100), P + "start_civil = yes")}
    {npt_tiers}
    {P}union_update = yes
}}
"""
    write(mod, f"common/scripted_effects/{P}policy.txt", effects.lstrip())
    write(mod, f"common/on_actions/{P}policy.txt", f"""on_actions = {{
    on_startup = {{ effect = {{ {reich} = {{ {P}startup = yes }} }} }}
    on_monthly = {{ effect = {{ {when(f'tag = {reich}', f'{P}monthly = yes')} }} }}
    on_daily = {{ effect = {{ {when(f'tag = {reich} {civil} country_exists = {reb}', f'{P}war_score = yes')} }} }}
    on_ruling_party_change = {{ effect = {{ {when(f'original_tag = {reich} has_government = communism has_idea = {P}red_support', f'remove_ideas = {P}red_support')} }} }}
    on_civil_war_end = {{ effect = {{
        {when(republic_leader + f" FROM = {{ original_tag = {reich} }}", f'{P}civil_won = yes')}
        {when(party_victor, f"clr_country_flag = {P}civil_active set_variable = {{ var = {UNREST} value = 35 }} "
              f"set_variable = {{ var = {PARTY} value = 50 }} "
              + when(done("republic"), f"uncomplete_national_focus = {{ focus = {P}republic uncomplete_children = yes refund_political_power = no }}"))}
    }} }}
}}
""")
    groups = {
        "unrest": ("Безумия правителя", f"Движуха: [?{UNREST}|0]/100. Два пункта в месяц, ещё один при войне. При 100 начинается революция.", ruler),
        "party": ("Партия НПТ", f"Влияние НПТ: [?{PARTY}|0]/100. От 65 действуют партийные штабы.", ruler),
        "civil": ("Война за республику", "Ахтямов ищет демократического покровителя. После победы определяется суверенитет.", civil),
        "court": ("Общий двор", f"Влияние при дворе: [?{BALANCE}|0]/100. При 65 преобладает Рейх, при 35 и ниже Ставка.", has_union),
        "external": ("Кампании за рубежом", "Посольства распространяют идеологию или предъявляют требования соседям.", either(
            done("world_press"), done("imperial_reach"), flag("red_campaign"))),
    }
    for key, (title, desc, _) in groups.items():
        loc[P + key], loc[P + key + "_desc"] = title, desc
    write(mod, f"common/decisions/categories/{P}policy.txt", "\n".join(
        f"{P + key} = {{ icon = generic_propaganda allowed = {{ original_tag = {reich} }} visible = {{ {gate} }} }}"
        for key, (_, _, gate) in groups.items()) + "\n")
    decisions = {key: [] for key in groups}

    def decision(group, key, title, desc, cost, gate, reward, repeat=0, ai="factor = 2", target=None):
        fid = P + key
        loc[fid], loc[fid + "_desc"] = title, desc
        gate = groups[group][2] + " " + gate
        targeting = "" if target is None else f"targets = {{ {' '.join(sorted(set(tags.values()) - {reich}))} }} target_trigger = {{ FROM = {{ {target} }} }}"
        check = gate if target is None else f"{gate} FROM = {{ {target} }}"
        timing = f"days_re_enable = {repeat}" if repeat else "fire_only_once = yes"
        decisions[group].append(f"""    {fid} = {{
        icon = generic_propaganda cost = {cost} {timing} {targeting}
        available = {{ {check} }}
        complete_effect = {{ {when(check, reward)} }}
        ai_will_do = {{ {ai} }}
    }}""")

    suppress_ai = f"factor = 1 modifier = {{ factor = 0 {no(minimum(UNREST, 65))} }}"
    decision("unrest", "odd_law", "Принять указ о картоне", "Канцелярия требует соблюдать новую санитарную норму.",
             25, minimum(UNREST, 10), change(UNREST, -10) + f" add_timed_idea = {{ idea = {P}carton days = 120 }}", 120, suppress_ai)
    decision("unrest", "cease_orders", "Остановить заводскую смену", "Указ требует прервать выпуск до следующего распоряжения.",
             35, minimum(UNREST, 20), change(UNREST, -20) + f" add_timed_idea = {{ idea = {P}closed_shift days = 120 }}", 180, suppress_ai)
    decision("unrest", "disband_call", "Распустить учебный набор", "Военные округа получают приказ отменить призыв на ближайший сбор.",
             25, f"{minimum(UNREST, 15)} has_manpower > 2999", change(UNREST, -15) + " add_manpower = -3000", 120, suppress_ai)
    decision("party", "party_schools", "Открыть партийные школы", "НПТ набирает преподавателей из заводских округов.",
             40, no(minimum(PARTY, 91)), change(PARTY, 9) + " " + change(UNREST, 5), 120)
    decision("party", "party_audit", "Проверить партийные ведомости", "Проверка сокращает число партийных распорядителей.",
             30, minimum(PARTY, 10), change(PARTY, -10) + " " + change(UNREST, -10), 120, suppress_ai)
    civil_helper = f"has_government = democratic is_subject = no has_war = no {no(flag('civil_helper'), flag('aid_wait'))}"
    decision("civil", "ask_aid", "Просить военную помощь", "Послы обращаются за военной поддержкой республики.",
             30, f"country_exists = {reb}", f"FROM = {{ set_country_flag = {{ flag = {P}aid_wait days = 120 }} country_event = {{ id = {P}events.2 }} }}",
             120, "factor = 4", civil_helper)
    decision("court", "party_court", "Созвать секретарей двора", "Секретари НПТ добиваются права распределять дворцовые расходы.",
             30, no(minimum(BALANCE, 90)), change(BALANCE, 10) + f" {P}union_update = yes", 90)
    decision("court", "kaz_court", "Пригласить советников Ставки", "Казуальные советники получают очередь распоряжаться общим бюджетом.",
             30, minimum(BALANCE, 10), change(BALANCE, -10) + f" {P}union_update = yes", 90)
    target_peace = f"exists = yes is_subject = no {no(f'has_war_with = {reich}', f'is_in_faction_with = {reich}')}"
    decision("external", "spread_npt", "Распространить влияние НПТ", "Посольство отправляет партийные книги в соседнюю страну.",
             40, f"{ruler} {done('world_press')}", "FROM = { add_popularity = { ideology = fascism popularity = 0.05 } "
             + mark("received_npt") + " }", 120, target=target_peace + f" is_neighbor_of = {reich} {no(flag('received_npt'))}")
    decision("external", "spread_union", "Отправить посольство общего двора", "Послы предлагают одновременно партийные школы и обряды Ставки.",
             40, f"{has_union} {done('imperial_reach')}",
             "FROM = { add_popularity = { ideology = fascism popularity = 0.03 } " + f"{P}casual = yes {mark('received_union')} }}",
             120, target=target_peace + " " + no(flag("received_union"), "ktits_is_kazualia = yes"))
    for key, name, desc, gate, group_gate in (
        ("world_goal", "Предъявить требования Всемирного рейха", "Партийные ведомства направляют соседу условия подчинения.",
         f"{ruler} {done('world_congress')}", f"is_neighbor_of = {reich}"),
        ("red_goal", "Обвинить соперника в ревизионизме", "Совет объявляет чужое правительство нарушителем нового порядка.",
         f"has_government = communism {flag('red_campaign')}", "has_government = communism"),
    ):
        decision("external", key, name, desc, 60, f"is_subject = no {gate}",
                 f"create_wargoal = {{ type = annex_everything target = FROM }} FROM = {{ {mark(key)} }}",
                 120, "factor = 4", target_peace + f" {group_gate} NOR = {{ has_truce_with = {reich} has_non_aggression_pact_with = {reich} {flag(key)} }}")
    write(mod, f"common/decisions/{P}policy.txt", "\n".join(
        f"{P + key} = {{\n" + "\n".join(values) + "\n}" for key, values in decisions.items()) + "\n")

    events = []

    def event(number, title, desc, options, trigger=""):
        eid = f"{P}events.{number}"
        loc[eid + ".t"], loc[eid + ".d"] = title, desc
        fields = [f"id = {eid}", f"title = {eid}.t", f"desc = {eid}.d", "is_triggered_only = yes"]
        if trigger:
            fields.append(block("trigger", trigger))
        for letter, (button, chance, effect) in zip("abc", options):
            ident = f"{eid}.{letter}"
            loc[ident] = button
            fields.append(block("option", f"name = {ident} ai_chance = {{ factor = {chance} }} {effect}"))
        events.append("country_event = {\n    " + "\n    ".join(fields) + "\n}")

    event(1, "Утренний доклад Барбинсберга",
          "Заводские ведомости показывают рост заказов, но командиры всё чаще получают два разных распоряжения к одному докладу. Ахтямов поручает партии следить за настроениями округов.",
          (("Открыть заседание", 100, ""),))
    aiding = f"has_government = democratic is_subject = no has_war = no country_exists = {reb} {reich} = {{ {civil} }}"
    event(2, "Просьба республиканцев", "Послы Ахтямова просят вступить в войну против партийного правительства.",
          (("Отклонить", 65, ""), ("Поддержать республиканцев", 35, when(aiding,
               f"add_to_war = {{ targeted_alliance = {reich} enemy = {reb} hostility_reason = asked_to_join single_target_only = yes }} "
               + when(f"has_war_with = {reb}", mark("civil_helper"))))), aiding)
    valid = f"{reich} = {{ {can_marry} }}"
    union = (f"{reich} = {{ puppet = {kaz} {mark('union')} set_cosmetic_tag = {P}union_name "
             f"set_variable = {{ var = {BALANCE} value = 50 }} }}")
    event(3, "Предложение из Барбинсберга", "Ахтямов предлагает Священному-Архо-Казуалу династический союз под общей короной.",
          (("Отказать", 65, when(valid, f"{reich} = {{ {mark('marriage_refused')} create_wargoal = {{ type = puppet_wargoal_focus target = {kaz} }} }}")),
           ("Принять общую корону", 35, when(valid, union))), valid)
    event(4, "После победы республики", "Стороны сверяют вклад в победу и объявляют новый порядок власти.",
          (("Утвердить республику", 100, ""),))
    release = f"{reich} = {{ is_subject_of = ROOT has_war = no }}"
    event(5, "Требование суверенитета", "Барбинсберг просит признать самостоятельность республики.",
          (("Сохранить прежние условия", 65, ""), ("Признать суверенитет", 35, when(release, f"end_puppet = {reich}"))), release)
    write(mod, f"events/{P}events.txt", f"add_namespace = {P}events\n\n" + "\n\n".join(events) + "\n")

    ideas = []
    for key, title, desc, modifier in (
        ("madness", "Безумный вождь", "Округа получают распоряжения прежде, чем успевают исполнить прежние.", "stability_factor = -0.07 political_power_factor = -0.10"),
        ("party_power", "Партийные штабы", "Секретари держат собственные ведомости заводов и мобилизации.", "industrial_capacity_factory = 0.10 mobilization_speed = 0.05"),
        ("red_support", "Агитация уравниловки", "Сторонники нового курса разъясняют единую ведомость на собраниях в округах.", "communism_drift = 0.10"),
        ("carton", "Санитарный указ", "Окружные комиссии отправляют часть личного состава на новые проверки.", "conscription_factor = -0.10"),
        ("closed_shift", "Простой заводских смен", "Мастера ждут разрешения снова открыть цеха.", "industrial_capacity_factory = -0.08"),
        ("cattle_supply", "Договоры армейских хозяйств", "Снабженцы распределяют излишки ферм между складами.", "supply_consumption_factor = -0.05"),
        ("equal_order", "Единая норма", "Склады выдают материалы по одинаковым ведомостям.", "consumer_goods_factor = -0.05 industrial_capacity_factory = -0.05"),
        ("union_reich", "Канцелярия Ахтямова", "Партийные секретари распоряжаются большей частью заказов двора.", "industrial_capacity_factory = 0.05"),
        ("union_kaz", "Распорядок Ставки", "Советники Ставки уговаривают округа реже менять утверждённые решения.", "stability_factor = 0.05"),
    ):
        fid = P + key
        loc[fid], loc[fid + "_desc"] = title, desc
        ideas.append(f"{fid} = {{ picture = generic_political_support allowed = {{ always = no }} modifier = {{ {modifier} }} }}")
    write(mod, f"common/ideas/{P}ideas.txt", "ideas = { country = {\n" + "\n".join(ideas) + "\n} }\n")
    loc.update({role: "Камиль Ахтямов", P + "red_leader": "Камиль Ахтямов", rule: "Политический путь Тямовского рейха"})
    for key, title in (("republic_name", "Тямовская Республика"), ("union_name", "Империумский союз")):
        loc[P + key], loc[P + key + "_DEF"], loc[P + key + "_ADJ"] = title, title, "Тямовск."
    write(mod, f"common/characters/{P}leaders.txt", f"""characters = {{
 {role} = {{ name = {role} country_leader = {{ ideology = despotism traits = {{ }} }} }}
 {P}red_leader = {{ name = {P}red_leader country_leader = {{ ideology = marxism traits = {{ }} }} }}
}}
""")
    history, = (mod / "history/countries").glob(f"{reich} - *.txt")
    body = history.read_text(encoding="utf-8-sig")
    body = re.sub(rf"(?m)^[ \t]*recruit_character = {P}\w+\n", "", body)
    history.write_text(body.rstrip() + f"\n\nrecruit_character = {role}\nrecruit_character = {P}red_leader\n", encoding="utf-8")
    options = []
    for key, name in zip(ROUTES, ("Всемирный рейх", "Тямовская республика", "Империумский союз", "Коммунизм по Хрущёву")):
        fid = rule + "_" + key
        loc[fid], loc[fid + "_desc"] = name, f"ИИ выбирает путь «{name}»."
        options.append(f"option = {{ name = {key} text = {fid} desc = {fid}_desc {'default = yes' if key == 'world' else ''} }}")
    write(mod, f"common/game_rules/{P}path.txt", f"{rule} = {{ name = {rule} group = RULE_GROUP_AI_BEHAVIOR\n" + "\n".join(options) + "\n}\n")
    for language in ("russian", "english"):
        L.write_yml(mod / f"localisation/{language}/{P}l_{language}.yml", language,
                    [(key, value if language == "russian" else L.translit(value)) for key, value in loc.items()])

def write_docs(sections):
    count = sum(map(len, sections.values()))
    lines = [
        "# Тямовский рейх — национальные фокусы",
        "",
        f"Отдельное дерево из {count} национальных фокусов. Политические направления и исходное положение страны заданы "
        "[лором](../lore/Contries-Description.md#тямовский-рейх-аналог-рейха). Сроки, тексты и численные эффекты предложены при реализации.",
        "",
        "## Безумия правителя и партия НПТ",
        "",
        "При старте «Утренний доклад Барбинсберга» вводит дух «Безумный вождь» с −7% стабильности и −10% прироста политической власти. «Движуха» стартует с 35, растёт на 2 ежемесячно и ещё на 1 в войне. При 100 начинается гражданская война. Указ о картоне за 25 ПВ снимает 10 «Движухи» и даёт −10% призывного населения на 120 дней. Простой смен за 35 ПВ снимает 20, но сокращает выпуск заводов на 8% на 120 дней. Роспуск учебного набора снимает 15 ценой 25 ПВ и 3000 людских ресурсов.",
        "",
        "Влияние НПТ начинается с 30. Партийные школы за 40 ПВ дают +9 влияния и +5 «Движухи». Проверка партийных ведомостей за 30 ПВ снимает по 10 влияния и «Движухи». При влиянии от 65 «Партийные штабы» дают +10% выпуска заводов и +5% скорости мобилизации. Исторический и обычный курс ИИ по умолчанию — Всемирный рейх. Настройка игры позволяет принудительно выбрать один из четырёх курсов.",
        "",
        "## Дипломатические и политические исходы",
        "",
        "- **Всемирный рейх.** Решения повышают популярность фашизма у соседей на 5 п. п. один раз за 40 ПВ. Поздний съезд открывает цели аннексии против независимых соседей за 60 ПВ при отсутствии войны, союза, перемирия и пакта.",
        "- **Республиканская война.** Барбинсберг остаётся за сторонниками Ахтямова при старте войны. НПТ поднимает фашистскую сторону с долей 45%. Демократии получают отдельное предложение вступить в эту войну. Последний замер в продолжающемся конфликте проверяет, превысил ли Ахтямов вклад в 40%, и выбирает крупнейшего согласившегося помощника с точностью до 1 п. п. При равном округлённом вкладе используется первый результат обхода. При победе и вкладе выше 40% республика суверенна. При меньшем или равном вкладе она становится марионеткой помощника с положительным вкладом, если такой есть. Возможны подчинение и требования независимости. Игровая проверка момента замера ещё нужна.",
        "- **Империумский союз.** Правитель Казуалии отвечает на династическое предложение. Отказ даёт Рейху цель подчинения. Согласие создаёт личную унию под названием «Империумский союз», оставляя Казуалии собственный тег и территорию в подчинении Рейха. Влияние двора начинается с 50. От 65 действует +5% выпуска заводов, до 35 включительно действует +5% стабильности. Решения за 30 ПВ меняют баланс на 10. Посольства за 40 ПВ один раз дают стране +3 п. п. популярности фашизма и +5 Казуальности.",
        "- **Коммунизм по Хрущёву.** Ахтямов меняет строй и получает дух с −5% требования к потребительским товарам и −5% выпуска заводов. Поздняя ветка даёт решения на оправдания против независимых коммунистических правительств вне общего альянса.",
        "- **Поддержка выбранной партии.** После выбора коммунистического пути поддержка коммунизма растёт на +0,10 в день до прихода к власти или 1095 дней. На остальных путях выбранная группа уже находится у власти, либо переворот немедленно устанавливает новый строй.",
        "- **Внешняя дипломатия.** Мирное сосуществование и курс присоединения взаимоисключаются. После капитуляции Соевой Рейх может разделить удерживаемые земли на марионетки; после капитуляции Федерации или СССР — организовать оккупационные округа и добывать ресурсы. Подробности и ограничения: [Тямштадты](../mechanics/Tyamstadts.md).",
        "- Каждая из четырёх политических веток удвоена: новые фокусы развивают партийные институты, республиканские хозяйства, общий двор и уравниловку. Названия, описания и награды придуманы при реализации.",
        "",
    ]
    titles = {key: title for group in sections.values() for key, title, *_ in group}
    for section, rows in sections.items():
        lines.extend((f"## {section}", "", "```mermaid", "flowchart TD"))
        drawn = set()
        for key, title, _, _, _, parent, exclusive in rows:
            node = f'{key}["{title}"]'
            if parent:
                lines.append(f'    {parent}["{titles[parent]}"] --> {node}')
            else:
                lines.append("    " + node)
            for rival in exclusive:
                pair = frozenset((key, rival))
                if pair not in drawn:
                    lines.append(f'    {key} -. "взаимоисключение" .- {rival}["{titles[rival]}"]')
                    drawn.add(pair)
        lines.extend(("```", "", "| Фокус | Дни | Описание | Эффект |", "|---|---:|---|---|"))
        lines.extend(f"| {title} | {days} | {desc} | {summary} |" for _, title, days, desc, summary, *_ in rows)
        lines.append("")
    path = L.REPO / "docs/focuses" / DOC
    path.write_text("\n".join(lines), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mod", type=Path, default=Path(L.DEFAULT_MOD))
    parser.add_argument("--write-docs", action="store_true")
    args = parser.parse_args()
    sections = build(args.mod)
    if args.write_docs:
        write_docs(sections)
