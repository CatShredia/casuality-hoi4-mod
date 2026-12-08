"""Generate the Black Kingdom and its Iracut diplomacy after the main country setup."""
import argparse
import re
from pathlib import Path

import lore_data as L

parser = argparse.ArgumentParser()
parser.add_argument("--mod", type=Path, default=Path(L.DEFAULT_MOD))
mod = parser.parse_args().mod
info = L.load_mod(mod)
tags = {lore: tag for tag, lore in info["tag2lore"].items()}
BLK, BRT, SOY, KAZ, SOV = (tags[key] for key in ("BLK", "BRT", "SOY", "CSL", "SVS"))
prefix = "ktits_black_"
loc = {}
decisions = {}
cats = {}
events = []
focuses = []
ideas = []
opinions = []


def write(path, content):
    target = mod / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8", newline="\n")


def key(suffix):
    return prefix + suffix


def localized(id_, name, desc):
    loc[id_] = name
    loc[id_ + "_desc"] = desc
    return id_


def flag(suffix):
    return f"has_country_flag = {key(suffix)}"


def mark(suffix, days=None):
    if days:
        return f"set_country_flag = {{ flag = {key(suffix)} days = {days} }}"
    return f"set_country_flag = {key(suffix)}"


def negate(trigger):
    return f"NOT = {{ {trigger} }}"


def either(*triggers):
    return "OR = { " + " ".join(triggers) + " }"


def at(tag, body):
    return f"{tag} = {{ {body} }}"


def when(trigger, effect):
    return f"if = {{ limit = {{ {trigger} }} {effect} }}\n"


def setvar(name, value):
    return f"set_variable = {{ var = {key(name)} value = {value} }}"


def adjust(name, amount):
    var = key(name)
    return (f"add_to_variable = {{ var = {var} value = {amount} }} "
            f"clamp_variable = {{ var = {var} min = 0 max = 100 }}")


def minimum(name, value):
    return f"check_variable = {{ var = {key(name)} value = {value} compare = greater_than_or_equals }}"


def event(number, title, description, *options, immediate=""):
    eid = f"ktits_black.{number}"
    loc[eid + ".t"] = title
    loc[eid + ".d"] = description
    body = []
    for index, (label, effect, weight) in enumerate(options):
        option = f"{eid}.o{index}"
        loc[option] = label
        body.append(f"option = {{ name = {option} ai_chance = {{ base = {weight} }} {effect} }}")
    events.append(f"country_event = {{\n id = {eid}\n title = {eid}.t\n desc = {eid}.d\n"
                  f" is_triggered_only = yes\n immediate = {{ {immediate} }}\n " +
                  "\n ".join(body) + "\n}\n")


def fire(number):
    return f"country_event = {{ id = ktits_black.{number} }}"


def category(suffix, title, desc, visible, allowed=None):
    cid = localized(key(suffix), title, desc)
    allowed = allowed or f"original_tag = {BLK}"
    cats[cid] = f"{cid} = {{ allowed = {{ {allowed} }} visible = {{ {visible} }} }}"
    decisions[cid] = []


def decision(category_id, suffix, title, desc, cost, effect, visible="", available="",
             cooldown=None, ai=4, target=""):
    did = localized(key(suffix), title, desc)
    if cooldown:
        cooldown = f"days_re_enable = {cooldown}"
    decisions[key(category_id)].append(
        f" {did} = {{\n  cost = {cost}\n  visible = {{ {visible} }}\n"
        f"  available = {{ {available} }}\n  {cooldown or ''}\n  {target}\n"
        f"  ai_will_do = {{ factor = {ai} }}\n  complete_effect = {{ {effect} }}\n }}")
    return did


def idea(suffix, title, description, modifiers):
    iid = localized(key(suffix), title, description)
    ideas.append(f"{iid} = {{ picture = generic_research_bonus allowed = {{ always = no }} "
                 f"allowed_civil_war = {{ always = yes }} removal_cost = -1 modifier = {{ {modifiers} }} }}")


def opinion(tag, value):
    suffix = f"neg{-value}" if value < 0 else str(value)
    oid = key(f"opinion_{suffix}")
    if oid not in loc:
        if value < 0:
            loc[oid] = "Сокрытие отчётов об оккупации"
        else:
            loc[oid] = "Дипломатические связи в Иракуте" if value < 40 else "Сближение с Токомэ"
        opinions.append(f"{oid} = {{ value = {value} }}")
    return f"add_opinion_modifier = {{ target = {tag} modifier = {oid} }}"


def gov(group):
    return f"has_government = {group}"


def popularity(group, amount):
    return f"{group} > {(amount - 0.001) / 100:.5f}"


def addpop(group, amount):
    return f"add_popularity = {{ ideology = {group} popularity = {amount} }}"


def politics(group):
    elections = "yes" if group == "democratic" else "no"
    return f"set_politics = {{ ruling_party = {group} elections_allowed = {elections} }}"


def focus_done(suffix):
    return f"has_completed_focus = {key('f_' + suffix)}"


start_name = "Чёрное королевство"
republic_name = "Чёрная республика"
for cosmetic, name in (("kingdom", start_name), ("republic", republic_name)):
    for group in ("", "_democratic", "_fascism", "_communism", "_neutrality", "_casuality", "_theology"):
        base = key(cosmetic) + group
        adjective = "чернокоролевский" if cosmetic == "kingdom" else "чернореспубликанский"
        loc[base], loc[base + "_DEF"], loc[base + "_ADJ"] = name, name, adjective

characters = {
    "sepukh": ("Сепух Такатака Развалюся", "despotism", "theology_ideology"),
    "damir": ("Дамир Чёрный", "fascism_ideology", "despotism", "leninism"),
    "regents": ("Совет регентов при Дипсики Хуйна Дрык", "theology_ideology"),
    "hirano": ("Мидзуки Хирано", "liberalism"),
}
loc[key("kuro")] = "Данька Куро"
character_source = []
for suffix, (name, *roles) in characters.items():
    cid = key(suffix)
    loc[cid] = name
    roles = " ".join(f'country_leader = {{ ideology = {role} expire = "1965.1.1" }}' for role in roles)
    character_source.append(f"{cid} = {{ {roles} }}")

crisis = key("unstable")
idea("unstable", "Нестабильное правительство",
     "Дворец взят, но указы новой власти уже оспаривают и в казармах, и на площадях.",
     "stability_factor = -0.10 political_power_factor = -0.10")
idea("public_industry", "Промышленность для людей", "Мастерские строят жильё и цеха по общему плану.",
     "production_speed_buildings_factor = 0.05")
idea("war_industry", "Промышленность прорыва", "Заводы работают по сводному графику военных заказов.",
     "industrial_capacity_factory = 0.05")
idea("communes", "Общинное хозяйство", "Приходы ведут запасы и помогают семьям на острове.",
     "stability_factor = 0.05")
idea("sleepy", "Сонный остров", "Рабочие больше не спешат, а капитаны научились ждать разгрузки.",
     "stability_factor = 0.05 production_speed_buildings_factor = -0.05")
idea("first_plan", "Первый промышленный план", "Верфи, склады и мастерские договорились о поставках.",
     "production_speed_buildings_factor = 0.05")
idea("fog_coast", "Берег против тумана", "Портовые смены взяли за правило будить друг друга к работе.",
     "production_speed_buildings_factor = 0.05")
idea("modernization", "Равенство и модернизация", "Рабочие советы распределяют людей и материалы между стройками.",
     "production_speed_buildings_factor = 0.05")
idea("army_depots", "Армейские склады", "Квартирмейстеры согласовали движение запасов между казармами и портами.",
     "supply_consumption_factor = -0.05")
idea("reserve", "Резерв острова", "Резервисты проходят сборы там, где их части займут позиции.",
     "conscription = 0.02")
for suffix, title, desc, value in (
    ("sphere_leader", "Центр Сферы Прорыва", "В Токомэ направляют ресурсы и заказы стран Сферы.", "0.05"),
    ("sphere_member", "Обязательства перед Сферой", "Заказы Токомэ получают первенство перед местными нуждами.", "-0.05"),
):
    idea(suffix, title, desc, f"production_speed_buildings_factor = {value} local_resources_factor = {value}")

close_crisis = (f"remove_ideas = {crisis} {mark('settled')} "
                f"{setvar('industrial', 20)}")
post_coup = flag("republic_declared")
settled = flag("settled")
active = f"{flag('contest_open')} {negate(settled)} {negate(flag('civil_war'))}"
event(1, "Токомэ перед штурмом",
      "Корабли входят в гавань Токомэ, а у Императорского дворца меняется караул. Сепух Такатака Развалюся ещё правит островом. "
      "Дамир собирает офицеров, и военные уже решили, куда пойдут на рассвете.",
      ("Следить за дворцом", "", 100))
event(2, "Судьба Сепуха",
      "Караул снял знаки королевской службы. В соседнем зале ждут решения о судьбе свергнутого правителя.",
      ("Оставить в живых", mark("sepukh_spared"), 65),
      ("Казнить", f"{mark('sepukh_dead')} retire_character = {key('sepukh')}", 35))
event(3, "Последний марш Дамира",
      "Дамир объявляет политическую борьбу оконченной. По улицам Токомэ строем идут чернорубашечники.",
      ("Закрепить новый порядок", when(negate(settled), "set_popularities = { fascism = 100 } " + close_crisis), 100))
event(4, "Возвращение прежнего порядка",
      "Сторонники трона вернулись в столицу. Храмовые общины готовятся принять распоряжения новой власти.",
      ("Завершить борьбу", close_crisis + " " + setvar("faith", 20), 100))

category("contest", "Судьба республики",
         "Реакционеры [?ktits_black_reaction] • Военные [?ktits_black_military] • Благосостояние [?ktits_black_welfare]",
         active)
camps = (
    ("reaction", "Переговоры с приверженцами трона", "Духовенство и сторонники Сепуха собирают силы.", "military"),
    ("military", "Укрепить военное командование", "Дамир убеждает офицеров поддержать порядок.", "reaction"),
    ("welfare", "Созвать народные собрания", "Демократы и коммунисты требуют социальных перемен.", "military"),
)
for camp, title, desc, opponent in camps:
    other_camps = " ".join(negate(flag("camp_" + other)) for other, *_ in camps if camp != other)
    decision("contest", "support_" + camp, title, desc, 25,
             f"{adjust(camp, 15)} {adjust(opponent, -5)} {mark('campaign_wait', 30)}",
             other_camps, negate(flag("campaign_wait")))
ready = negate(flag("coup_wait"))
civil_war = (
    when(flag("sepukh_dead"), f"promote_character = {{ character = {key('regents')} ideology = theology_ideology }}")
    + f" else = {{ promote_character = {{ character = {key('sepukh')} ideology = theology_ideology }} }} "
    + f"{mark('civil_war')} {politics('theology')} "
    f"promote_character = {{ character = {key('damir')} ideology = fascism_ideology }} "
    f"start_civil_war = {{ ideology = fascism ruling_party = theology size = 0.40 keep_political_leader = no "
    f"{mark('civil_war')} {mark('republic_declared')} set_cosmetic_tag = {key('republic')} "
    f"add_ideas = {crisis} }}")
decision("contest", "restore", "Восстановить прежний порядок",
         "Сторонники трона больше не ждут согласия военного правительства.", 0, civil_war,
         flag("camp_reaction"), f"{minimum('reaction', 70)} {ready} has_civil_war = no")
decision("contest", "second_march", "Второй марш на столицу",
         "Офицеры Дамира требуют от правительства распустить оппозицию.", 0,
         f"{mark('damir_won')} clr_country_flag = {key('contest_open')} "
         f"promote_character = {{ character = {key('damir')} ideology = fascism_ideology }} {politics('fascism')} "
         "set_popularities = { fascism = 100 } " + close_crisis,
         f"{flag('camp_military')} {negate(flag('damir_won'))}", f"{minimum('military',70)} {ready}")
decision("contest", "people_first", "Народ прежде государства",
         "Народные собрания направляют представителей в новый временный кабинет.", 0,
         f"{mark('welfare_won')} {close_crisis}", flag("camp_welfare"), f"{minimum('welfare',70)} {ready}")

category("campaign", "Политические кампании", "Новые партии обращаются к рабочим, офицерам и семьям острова.",
         either(flag("damir_won"), focus_done("democracy"), focus_done("communism")))
for route, group, title, desc in (
    ("damir_won", "fascism", "Кампания чернорубашечников", "Офицеры и сторонники Дамира обходят гарнизоны и мастерские."),
    ("democracy", "democratic", "Кампания за выборы", "Сторонники выборов созывают встречи в городах."),
    ("communism", "communism", "Рабочая агитация", "Представители рабочих советов выступают на заводах."),
):
    unlocked = flag(route) if route == "damir_won" else focus_done(route)
    decision("campaign", "campaign_" + group, title, desc, 25, addpop(group, 0.10),
             f"{unlocked} {negate(gov(group))}", negate(popularity(group, 50)), cooldown=30)
decision("campaign", "parade", "Парад Чернорубашечников",
         "Чернорубашечники проходят по улицам Токомэ под марш военного оркестра.", 25,
         "add_war_support = 0.03", f"{gov('fascism')} {focus_done('blackshirts')}", cooldown=180)
decision("campaign", "aid", "Общинная помощь",
         "Приходы собирают пожертвования и распределяют запасы среди прихожан.", 50,
         "add_stability = 0.03", f"{settled} {gov('theology')}", minimum("faith", 50), cooldown=180)

# Political transitions are applied in country scope and shared by focuses and events.
coup = (
    f"{mark('republic_declared')} {mark('coup_wait', 90)} set_cosmetic_tag = {key('republic')} "
    f"add_ideas = {crisis} promote_character = {{ character = {key('damir')} ideology = despotism }} "
    f"{setvar('reaction', 30)} {setvar('military', 40)} {setvar('welfare', 30)}")
event(5, "Штурм Императорского дворца",
      "Войска Дамира заняли дворец. Утром Токомэ читают первое распоряжение Чёрной республики.",
      ("Принять известие", "", 100))
event(6, "Движение на дворец", "Военные собираются у ворот дворца.",
      ("", "", 100), immediate=when(negate(post_coup),
          f"{key('coup')} = yes complete_national_focus = {key('f_coup')}"))
events[-1] = events[-1].replace("is_triggered_only = yes", "is_triggered_only = yes\n hidden = yes")

not_puppet = negate(f"is_subject_of = {KAZ}")
puppet = f"is_subject_of = {KAZ}"
public = either(gov("democratic"), gov("communism"))
no_crisis = f"{settled} {negate(flag('civil_war'))}"
is_black = f"original_tag = {BLK}"
republic = f"{is_black} {post_coup}"
policies = {
    "fascism": ("damir", "fascism_ideology"),
    "democratic": ("hirano", "liberalism"),
    "communism": ("damir", "leninism"),
}


def promote(character, ideology):
    return f"promote_character = {{ character = {key(character)} ideology = {ideology} }}"


def new_government(group):
    character, ideology = policies[group]
    name_change = ""
    if group == "communism":
        name_change = f" set_character_name = {{ character = {key('damir')} name = {key('kuro')} }}"
    return f"{politics(group)} {promote(character, ideology)}{name_change}"


rule_id = f"ktits_{BLK.lower()}_paths"
rule_loc = f"KTITS_RULE_{BLK}_PATHS"
rule_options = {
    "DEFAULT": ("ИИ выбирает по весам", "Военные, реакционеры и сторонники благосостояния соперничают за выбор курса."),
    "THEOLOGY": ("Реставрация Сепуха", "ИИ поддержит реакционеров и вступит в гражданскую войну против Дамира."),
    "FASCISM": ("Победа Дамира", "ИИ поддержит военных и проведёт второй марш на столицу."),
    "DEMOCRACY": ("Гражданское правительство", "ИИ поддержит сторонников благосостояния и выберет демократию."),
    "COMMUNISM": ("Равенство и модернизация", "ИИ поддержит сторонников благосостояния и выберет коммунизм."),
}
forced_options = {
    "reaction": ("THEOLOGY",),
    "military": ("FASCISM",),
    "welfare": ("DEMOCRACY", "COMMUNISM"),
    "democracy": ("DEMOCRACY",),
    "communism": ("COMMUNISM",),
}


def ai_focus(suffix, weight):
    options = forced_options.get(suffix)
    if not options:
        return f"ai_will_do = {{ factor = {weight} }}"
    selected = either(*(f"has_game_rule = {{ rule = {rule_id} option = {option} }}" for option in options))
    default = f"has_game_rule = {{ rule = {rule_id} option = DEFAULT }}"
    return (
        f"ai_will_do = {{ factor = {weight} "
        f"modifier = {{ factor = 0 {negate(default)} {negate(selected)} }} "
        f"modifier = {{ factor = 100 {selected} }} }}")

def focus(suffix, title, description, x, y, days, effect, parent="", condition="", rivals=(),
          ai=5, *, icon="major_war"):
    fid = localized(key("f_" + suffix), title, description)
    lines = [f" id = {fid}", f" icon = GFX_goal_generic_{icon}", f" x = {x} y = {y} cost = {days // 7}"]
    parents = (parent,) if isinstance(parent, str) and parent else parent
    for requirement in parents:
        lines.append(f" prerequisite = {{ focus = {key('f_' + requirement)} }}")
    if rivals:
        lines.append(" mutually_exclusive = { " + " ".join(f"focus = {key('f_' + item)}" for item in rivals) + " }")
    if condition:
        lines.append(f" available = {{ {condition} }}")
    lines += [" " + ai_focus(suffix, ai), f" completion_reward = {{ {effect} }}"]
    focuses.append("focus = {\n" + "\n".join(lines) + "\n}")


def build_condition(kind, count, coastal=False):
    return ("impassable = no " + ("is_coastal = yes " if coastal else "")
            + f"free_building_slots = {{ building = {kind} size > {count - 1} include_locked = no }}")


def construct(kind, count):
    return f"add_building_construction = {{ type = {kind} level = {count} instant_build = yes }}"


pending_builds = []
def focus_build(kind, count, coastal=False):
    condition = build_condition(kind, 1, coastal)
    name = "pending_" + kind
    if (name, condition, kind) not in pending_builds:
        pending_builds.append((name, condition, kind))
    return f"add_to_variable = {{ var = {key(name)} value = {count} }} {key('pending_construction')} = yes"


def research(category):
    return f"add_tech_bonus = {{ bonus = 0.5 uses = 1 category = {category} }}"


def casual(delta):
    return ("add_to_variable = { var = ktits_casuality value = " + str(delta) +
            " } clamp_variable = { var = ktits_casuality min = 0 max = 100 } ktits_casuality_update = yes")


def capital_factory(kind):
    condition = f"is_controlled_by = ROOT is_owned_by = ROOT {build_condition(kind, 1)}"
    can_build = at("capital_scope", condition)
    return can_build, at("capital_scope", construct(kind, 1))


category("industry", "Цена модернизации",
         "Верфи и мастерские ждут новых заказов. Подготовка промышленности [?ktits_black_industrial].",
         f"{no_crisis} {negate(flag('plan_done'))}")
for suffix, title, desc, kind, extra in (
    ("civil_contract", "Расширить гражданские верфи", "Гражданские мастерские готовят места для новых заказов.",
     "industrial_complex", ""),
    ("mil_contract", "Военные заказы", "Военное ведомство предлагает заводам перейти на выпуск снаряжения.",
     "arms_factory", "add_stability = -0.02"),
    ("labor", "Условия труда", "Рабочие требуют безопасных цехов и предсказуемых смен.", None, "add_stability = 0.03"),
):
    condition, construction = capital_factory(kind) if kind else ("", "")
    decision("industry", suffix, title, desc, 50,
             f"{adjust('industrial', 10 if kind else 5)} {mark('industrial_wait', 90)} {construction} {extra}",
             available=f"{negate(flag('industrial_wait'))} {condition}")
decision("industry", "first_industrial_plan", "Завершить первый промышленный план",
         "После сверки заказов и смет правительство подписывает первый общий план.", 0,
         f"{mark('plan_done')} add_ideas = {key('first_plan')}", available=minimum("industrial", 60))

targets = {
    "irakikkistan": (tags["IRK"], "Иракиккистан"),
    "irrakia": (tags["IRR"], "Ирракия"),
    "musi": (tags["MUS"], "Муси"),
}
black_target = "event_target:ktits_black_republic"
still_republic = f"country_exists = {black_target} " + at(black_target, post_coup)
open_diplomacy = f"{no_crisis} {either(public, gov('fascism'))}"


def irakut_mission(influence, relations):
    return " ".join(
        when(f"country_exists = {tag} {negate(f'has_war_with = {tag}')}",
             adjust("influence_" + suffix, influence) + " " + opinion(tag, relations))
        for suffix, (tag, _) in targets.items()
    )


influence_checks = []
category("influence", "Влияние в Иракуте", "Посланники Токомэ ищут партнёров в портах и столицах Иракута. "
         "Иракиккистан [?ktits_black_influence_irakikkistan] • Ирракия [?ktits_black_influence_irrakia] • Муси [?ktits_black_influence_musi].",
         open_diplomacy)
rivals = either(f"original_tag = {BRT}", f"original_tag = {SOY}")
category("rivalry", "Соперничество в Иракуте",
         "Посланники Токомэ предлагают соседям сотрудничество, а прежние партнёры Иракута защищают свои связи.",
         "ktits_black_rivalry_visible = yes", rivals)
agreement_events = {"democratic": 21, "communism": 22, "fascism": 23}
sphere_active = f"{flag('sphere_formed')} is_faction_leader = yes {gov('fascism')}"
eligible_join = "is_in_faction = no is_subject = no NOT = { ktits_ally_barred = yes }"
sphere_member_eligible = f"{eligible_join} {negate(gov('casuality'))}"
for suffix, (tag, name) in targets.items():
    influence = "influence_" + suffix
    exists = f"country_exists = {tag}"
    peace = negate(f"has_war_with = {tag}")
    influence_checks.append(f"AND = {{ {exists} {at(black_target, minimum(influence, 20))} }}")
    decision("influence", "court_" + suffix, f"Укрепить связи: {name}",
             f"Посланники Токомэ прибывают в страну {name} с предложениями о сотрудничестве.",
             50, adjust(influence, 20), exists, f"{peace} {negate(minimum(influence, 100))}", cooldown=90)
    for group, number in agreement_events.items():
        relation = f"last_agreement_{group}_{suffix}"
        extra = f"{sphere_active} {at(tag, sphere_member_eligible)}" if group == "fascism" else ""
        decision("influence", f"{group}_deal_{suffix}", f"Предложить сотрудничество: {name}",
                 "Дипломаты подготовили условия соглашения и ждут решения местного правительства.",
                 0, f"{mark(relation)} {at(tag, fire(number))}",
                 f"{exists} {gov(group)} {negate(flag(relation))}",
                 f"{peace} {minimum(influence, 60)} {extra}")
    for actor, mode, title, desc, amount, relations in (
        (BRT, "british", "Предложить защиту Муси" if suffix == "musi" else "Укрепить связи с администрацией",
         "Посол обещает безопасность берегов и привозит с собой проект договора." if suffix == "musi" else
         "Большой Джон напоминает своим представителям, кто подписывает распоряжения и оплачивает печати.",
         -15 if suffix == "musi" else -20, 10),
        (SOY, "soy", "Поддержать торговцев Муси" if suffix == "musi" else "Расширить торговые связи",
         "Торговые дома отправляют в Муси специалистов и новые контракты." if suffix == "musi" else
         "Купцы предлагают порты и товары, стараясь опередить посланников Токомэ.",
         -15 if suffix == "musi" else -10, 10 if suffix == "musi" else 5),
    ):
        gate = (at(tag, f"is_subject_of = {actor}") if actor == BRT and suffix != "musi" else peace)
        visible = f"tag = {actor} {still_republic} {exists} {at(black_target, minimum(influence, 20))} {gate}"
        decision("rivalry", f"{mode}_{suffix}", f"{title} — {name}", desc, 50,
                 when(visible, f"{at(black_target, adjust(influence, amount))} {opinion(tag, relations)}"),
                 visible, visible, cooldown=90, ai=4)
event(21, "Торговое соглашение с Токомэ",
      "Посол Чёрной республики предлагает закрепить торговые связи договором.",
      ("Принять соглашение", opinion(black_target, 10), 70), ("Отклонить", "", 30))
event(22, "Помощь промышленности",
      "Токомэ предлагает направить специалистов и согласовать программу модернизации.",
      ("Принять предложение", f"{opinion(black_target, 10)} add_to_variable = {{ var = ktits_spec_foreign value = 5 }}", 70),
      ("Отклонить", "", 30))
event(23, "Приглашение в Сферу",
      "Токомэ приглашает страну в Дамирскую Сферу Прорыва. Договор отдаёт правительству Дамира первенство в распределении заказов.",
      ("Вступить", when(f"{still_republic} {sphere_member_eligible} {negate(f'has_war_with = {black_target}')} "
                       + at(black_target, sphere_active), at(black_target, "add_to_faction = ROOT")), 35),
      ("Отклонить", "", 65))

category("sphere", "Дамирская Сфера Прорыва", "Токомэ предлагает соседям объединение под своим руководством.",
         f"{gov('fascism')} {focus_done('sphere')}")
decision("sphere", "found_sphere", "Учредить Дамирскую Сферу Прорыва",
         "Дипломаты подготовили устав союза и место для подписей будущих участников.", 0,
         f"create_faction_from_template = {{ template = ktits_alliance_template name = {key('faction_name')} }} {mark('sphere_formed')}",
         "is_in_faction = no", "ktits_ally_can_found = yes")
loc[key("faction_name")] = "Дамирская Сфера Прорыва"


def invite_from(country, root):
    return when(f"country_exists = {root} {at(root, eligible_join)}",
                at(country, when("ktits_ally_can_found = yes",
                                 "create_faction_from_template = ktits_alliance_template add_to_faction = " + root)
                   + " else_if = { limit = { is_faction_leader = yes } add_to_faction = " + root + " }"
                   + f" else = {{ every_allied_country = {{ limit = {{ is_faction_leader = yes }} add_to_faction = {root} }} }}"))


for i, partner, suffix, title in (
    (24, BRT, "british_orbit", "Сближение с Бриттаном"),
    (25, SOV, "soviet_alliance", "Союз с Советским Союзом"),
):
    event(i, title, "Токомэ направил предложение о дипломатическом и военном сближении.",
          ("Согласиться", when(f"{negate(f'has_war_with = {black_target}')} is_subject = no",
                               invite_from("ROOT", black_target)), 70), ("Отказать", "", 30))
category("british_orbit", "Переговоры с Бриттаном", "Дипломаты Токомэ продолжают разговор, начатый после примирения.",
         f"{gov('democratic')} {focus_done('peace')}")
decision("british_orbit", "ask_british", "Предложить сближение с Бриттаном",
         "Посол в Джоне просит связать судьбу республики с британским союзом.", 0,
         f"{mark('british_asked')} {at(BRT, fire(24))}", f"country_exists = {BRT} {negate(flag('british_asked'))}",
         f"{eligible_join} {negate(f'has_war_with = {BRT}')}")

coastal_fort = (
    "capital_scope = { if = { limit = { is_controlled_by = ROOT is_owned_by = ROOT is_coastal = yes } "
    "add_building_construction = { type = coastal_bunker level = 1 instant_build = yes "
    "province = { limit_to_coastal = yes } } } }")

# Focus titles and descriptions follow docs/focuses/Black-Kingdom-Focus-Tree.md.
focus('coup', 'Штурм Императорского дворца',
      'Солдаты Дамира идут к дворцу, и старая власть теряет контроль над столицей.',
      0, 0, 35, when(negate(post_coup), key('coup') + ' = yes'), '', '', (), 1000)
focus('sepukh', 'Судьба Сепуха',
      'Новая власть решает судьбу свергнутого правителя.',
      0, 1, 35, fire(2) + " add_political_power = 25", 'coup', post_coup, (), 300)
focus('contest', 'Судьба республики',
      'Площадь перед дворцом опустела, но спор о будущем только начался.',
      0, 2, 35, mark("contest_open") + " add_political_power = 25", 'sepukh', either(flag("sepukh_dead"), flag("sepukh_spared")), (), 300)
focus('reaction', 'Консолидация реакционеров',
      'Сторонники трона объединяются против республики.',
      -2, 3, 35, mark("camp_reaction") + " " + adjust("reaction", 15), 'contest', active, ('military', 'welfare'), 60)
focus('military', 'Разгром оппозиции модернизации',
      'Дамир объявляет противников модернизации угрозой для страны.',
      0, 3, 35, mark("camp_military") + " " + adjust("military", 15), 'contest', active, ('reaction', 'welfare'), 96)
focus('welfare', 'Национальное благосостояние — главное',
      'Сторонники перемен требуют, чтобы развитие служило людям.',
      3, 3, 35, mark("camp_welfare") + " " + adjust("welfare", 15), 'contest', active, ('reaction', 'military'), 60)
focus('victory', 'Победа Дамира',
      'Дамир закрепляет власть после борьбы за будущее страны.',
      0, 4, 35, "add_war_support = 0.05", '', flag("damir_won"), (), 20)
focus('blackshirts', 'Чёрнорубашечники у власти',
      'Новая власть проводит марш и обещает стране силу.',
      0, 5, 70, new_government("fascism") + " add_stability = 0.05 " + fire(3), 'victory',
      either(gov("fascism"), popularity("fascism", 50)), (), 15)
focus('sphere', 'Дамирская Сфера Прорыва',
      'Токомэ предлагает соседям объединение под своим руководством.',
      0, 6, 70, "add_political_power = 50", 'blackshirts', gov("fascism"), (), 5)
focus('democracy', 'Демократический выбор',
      'Сторонники выборного правительства добиваются мирной передачи власти.',
      2, 4, 35, addpop("democratic", 0.10), 'welfare', flag("welfare_won"), ('communism',), 60)
focus('civil_cabinet', 'Гражданское правительство',
      'Президент Мидзуки Хирано собирает кабинет и обещает открытые выборы.',
      2, 5, 70, new_government("democratic") + " add_stability = 0.05", 'democracy', popularity("democratic", 50), (), 5)
focus('peace', 'Мир с Бриттаном',
      'Дипломаты в Токомэ предлагают Большому Джону открыть новую страницу отношений.',
      2, 6, 70, opinion(BRT, 40), 'civil_cabinet', f"country_exists = {BRT} {gov('democratic')}", (), 5)
focus('communism', 'Коммунистический выбор',
      'Движение за равенство выдвигает собственную программу модернизации.',
      4, 4, 35, addpop("communism", 0.10), 'welfare', flag("welfare_won"), ('democracy',), 60)
focus('equality', 'Равенство и модернизация',
      'Данька Куро обещает рабочим новую республику и быстро составляет списки сторонников.',
      4, 5, 70, new_government("communism") + f" add_ideas = {key('modernization')}", 'communism', popularity("communism", 50), (), 5)
focus('soviet', 'Союз с Советским Союзом',
      'Токомэ направляет в Ваньград предложение о сотрудничестве.',
      4, 6, 70, opinion(SOV, 40) + " " + when(eligible_join, at(SOV, fire(25))), 'equality',
      f"country_exists = {SOV} {gov('communism')} {either(eligible_join, f'is_in_faction_with = {SOV}')} "
      f"{negate(f'has_war_with = {SOV}')}", (), 5)
focus('fog', 'Туман над морем',
      'С моря пришёл туман, и на острове обсуждают, что он несёт вместе с собой.',
      7, 0, 35, casual(-5), '', not_puppet, (), 5)
focus('watch', 'Дозоры на причалах',
      'Портовые дозорные проверяют грузы и не дают смене уснуть у ворот.',
      7, 1, 70, casual(-5) + " add_war_support = 0.03", 'fog', not_puppet, (), 5)
focus('workday', 'Рабочий день без дремоты',
      'На верфях возвращают расписания, забытые где-то между завтраком и отдыхом.',
      7, 2, 70, casual(-10) + " add_stability = 0.03", 'watch', not_puppet, (), 5)
focus('coast', 'Берег против тумана',
      'Общины и портовые рабочие договорились будить друг друга вовремя.',
      7, 3, 70, casual(-10) + f" add_ideas = {key('fog_coast')}", 'workday', not_puppet, (), 5)
focus('visit', 'Визит из Ставки',
      'Посланники Казуалии добрались до острова и первым делом попросили отдохнуть.',
      9, 0, 35, "add_stability = 0.03", '', puppet, (), 5)
focus('hammocks', 'Гамаки у причалов',
      'У каждого причала появился гамак; разгрузка теперь начинается после отдыха.',
      9, 1, 70, "add_political_power = 50", 'visit', puppet, (), 5)
focus('sleepy_yards', 'Сонные верфи',
      'Корабли строят неторопливо: рабочие уверены, что море подождёт.',
      9, 2, 70, focus_build("dockyard", 1, coastal=True), 'hammocks', puppet, (), 5)
focus('sleepy_island', 'Остров неторопливых',
      'В портах привыкли сверять расписание с погодой и настроением.',
      9, 3, 70, f"add_ideas = {key('sleepy')}", 'sleepy_yards', puppet, (), 5)
focus('economy', 'Хозяйство острова',
      'Правительство пересчитывает склады, дороги и возможности островной промышленности.',
      13, 0, 35, "add_political_power = 50", '', no_crisis, (), 5)
focus('public_industry', 'Благосостояние и промышленность',
      'Заводские планы должны учитывать и тех, кто работает у станков.',
      11, 1, 70, f"add_ideas = {key('public_industry')}", 'economy', public, (), 5)
focus('schools', 'Школы при заводах',
      'На вечерних занятиях рабочие учатся читать чертежи и считать детали.',
      11, 2, 70, focus_build("industrial_complex", 1) + " add_to_variable = { var = ktits_spec_own value = 5 } ktits_education_update = yes", 'public_industry', public, (), 5)
focus('communities', 'Общины и рабочие',
      'Общины и рабочие советы спорят о плане, пока не приходят к общему решению.',
      11, 3, 70, "add_stability = 0.05", 'schools', public, (), 5)
focus('war_industry', 'Промышленность прорыва',
      'Военное руководство требует от промышленников ускорить выполнение заказов.',
      13, 1, 70, f"add_ideas = {key('war_industry')}", 'economy', gov("fascism"), (), 5)
focus('military_orders', 'Военные заказы',
      'Заводы получают долгосрочные заказы и список сроков без права опоздания.',
      13, 2, 70, focus_build("arms_factory", 1), 'war_industry', gov("fascism"), (), 5)
focus('expansion_factories', 'Фабрики для экспансии',
      'Новые цеха снабжают армию для походов за пределы острова.',
      13, 3, 70, focus_build("arms_factory", 1) + " add_war_support = 0.03", 'military_orders', gov("fascism"), (), 5)
focus('temple_economy', 'Хозяйство общин',
      'Храмовые общины организуют склады и помощь семьям прихожан.',
      15, 1, 70, f"add_ideas = {key('communes')}", 'economy', gov("theology"), (), 5)
focus('temple_gifts', 'Дары храмам',
      'Пожертвования идут на общие запасы, а священнослужители ведут их учёт.',
      15, 2, 70, adjust("faith", 10) + " add_political_power = 25", 'temple_economy', gov("theology"), (), 5)
focus('mutual_aid', 'Общинная помощь',
      'Приходы распределяют запасы и укрепляют доверие к духовной власти.',
      15, 3, 70, adjust("faith", 20) + " add_stability = 0.03", 'temple_gifts', gov("theology"), (), 5)
focus('navy', 'Защита островных вод',
      'На острове знают: снабжение и безопасность начинаются у причала.',
      20, 0, 35, "navy_experience = 25", '', '', (), 5)
focus('shipyards', 'Расширить верфи',
      'Верфи получают новые стапели и заказы на ремонт.',
      17, 1, 70, focus_build("dockyard", 2, coastal=True), 'navy', '', (), 5)
focus('escorts', 'Эскорт торговых путей',
      'Командиры учатся сопровождать конвои через дальние воды.',
      17, 2, 70, research("mio_cat_tech_all_destroyer_and_modules"), 'shipyards', '', (), 5)
focus('sea_supply', 'Линии снабжения через море',
      'Капитаны и портовые службы согласовывают маршруты конвоев.',
      17, 3, 70, "add_equipment_to_stockpile = { type = convoy_1 amount = 50 producer = ROOT }", 'escorts', '', (), 5)
focus('naval_air', 'Морская авиация',
      'Лётчики учатся искать корабли над морем, где нет ориентиров.',
      19, 1, 70, research("naval_bomber"), 'navy', '', (), 5)
focus('air_patrol', 'Разведка над волнами',
      'Патрули докладывают о движении судов до возвращения в порт.',
      19, 2, 70, "air_experience = 25", 'naval_air', '', (), 5)
focus('navy_plan', 'План развития флота',
      'Морское ведомство выбирает, какие силы строить в первую очередь.',
      22, 1, 35, "navy_experience = 25", 'navy', '', (), 5)
focus('high_seas', 'Силы открытого моря',
      'Адмиралы готовят соединения для действий вдали от острова.',
      21, 2, 70, research("mio_cat_tech_all_cruiser_and_modules"), 'navy_plan', '', ('coastal_fleet',), 5)
focus('high_seas_drill', 'Подготовка крупных соединений',
      'Штабы учатся координировать корабли и авиагруппы в дальнем походе.',
      21, 3, 70, "navy_experience = 50", 'high_seas', '', (), 5)
focus('coastal_fleet', 'Защита прибрежных вод',
      'Флот сосредоточится на обороне острова и сопровождении конвоев.',
      23, 2, 70, research("mio_cat_tech_all_destroyer_and_modules"), 'navy_plan', '', ('high_seas',), 5)
focus('coastal_drill', 'Подготовка эскорта',
      'Экипажи отрабатывают поиск подлодок и охрану торговых судов.',
      23, 3, 70, "navy_experience = 50", 'coastal_fleet', '', (), 5)
focus('army', 'Армия острова',
      'Командование проверяет численность частей и запасы снаряжения.',
      29, 0, 35, "army_experience = 25", '', '', (), 5)
focus('infantry', 'Подготовка пехоты',
      'Инструкторы учат новобранцев действовать вместе в горах и на равнинах.',
      29, 1, 70, research("infantry_weapons"), 'army', '', (), 5)
focus('army_depot', 'Снабжение частей',
      'Армейские склады согласовывают поставки с железными дорогами и портами.',
      25, 2, 70, f"add_ideas = {key('army_depots')}", 'infantry', '', (), 5)
focus('coastal_forts', 'Оборона побережья',
      'Гарнизоны готовят позиции на вероятных направлениях высадки.',
      27, 2, 70, coastal_fort, 'infantry', '', ('expeditions',), 5)
focus('reserve', 'Резерв острова',
      'Резервисты регулярно возвращаются на учения, чтобы знать свои позиции.',
      27, 3, 70, f"add_ideas = {key('reserve')}", 'coastal_forts', '', (), 5)
focus('expeditions', 'Подготовка экспедиций',
      'Командиры разрабатывают планы переброски войск за море.',
      31, 2, 70, "army_experience = 25 add_war_support = 0.03", 'infantry', '', ('coastal_forts',), 5)
focus('marines', 'Учения морской пехоты',
      'Части учатся высаживаться с кораблей и закрепляться на берегу.',
      31, 3, 70, research("marine_tech"), 'expeditions', '', (), 5)

# Political outcomes have their own continuations. The civil-war winners can
# start their routes even when the winning side inherited a fresh focus tree.
theology = f"{no_crisis} {gov('theology')}"
fascism = f"{no_crisis} {gov('fascism')}"
democratic = f"{no_crisis} {gov('democratic')}"
communism = f"{no_crisis} {gov('communism')}"
idea("restored_court", "Восстановленный двор",
     "Из дворца вновь рассылают распоряжения, скреплённые печатями храмовых общин.",
     "political_power_gain = 0.10")
idea("closed_island", "Закрытые гавани",
     "Приходы пополняют запасы, пока дозоры сверяют списки судов у острова.",
     "stability_factor = 0.05 war_support_factor = -0.05")
idea("civic_charter", "Гражданские гарантии",
     "В городских канцеляриях вывешивают правила, по которым жители могут обратиться к правительству.",
     "stability_factor = 0.05")
idea("worker_schools", "Рабочие училища",
     "Мастера уходят из цехов после смены, чтобы учить рабочих читать чертежи.",
     "industrial_capacity_factory = 0.05")
idea("occupation_staff", "Заморские комендатуры",
     "Коменданты ведут общие списки гарнизонов и согласуют их снабжение с портами.",
     "resistance_growth = -0.10")

focus('restored_court', 'Восстановить двор',
      'После войны посланники общин снова поднимаются по ступеням Императорского дворца.',
      -4, 4, 35, f"add_ideas = {key('restored_court')}", condition=theology, ai=20, icon="political_pressure")
focus('temple_registers', 'Приходские книги',
      'Священнослужители восстанавливают записи о семьях, запасах и пожертвованиях.',
      -4, 5, 35, adjust("faith", 15) + " add_political_power = 25",
      'restored_court', theology, icon="political_pressure")
focus('temple_schools', 'Школы при храмах',
      'Учителя при храмах берут на обучение тех, кто потерял школу во время войны.',
      -4, 6, 70, "add_to_variable = { var = ktits_spec_own value = 5 } ktits_education_update = yes",
      'temple_registers', theology, icon="production")
focus('closed_island', 'Закрыть гавани',
      'Двор возвращает дозоры в гавани и поручает общинам обеспечивать остров своими запасами.',
      -4, 7, 70, f"add_ideas = {key('closed_island')} " + coastal_fort,
      'temple_schools', theology, icon="defence")

focus('irakut_command', 'Штаб походов за пролив',
      'В штабе Токомэ сводят карты высадок и списки судов, которые могут взять десант.',
      -1, 7, 35, research("marine_tech") + " army_experience = 20",
      'blackshirts', fascism, ai=15, icon="major_war")
focus('sphere_mission', 'Посланники Сферы Прорыва',
      'Офицеры и дипломаты везут один устав в три столицы Иракута.',
      1, 7, 35, irakut_mission(20, 10), 'sphere', fascism, ai=15, icon="political_pressure")
focus('occupation_staff', 'Управление заморскими округами',
      'Коменданты собирают сведения о портах и готовят администрации для занятых округов.',
      1, 8, 35, f"add_ideas = {key('occupation_staff')} add_political_power = 25",
      ('irakut_command', 'sphere_mission'), fascism, icon="political_pressure")
for column, (suffix, (tag, title)) in enumerate(targets.items()):
    target_gate = (
        f"country_exists = {tag} is_subject = no "
        + at(tag, f"{negate('is_subject_of = ROOT')} {negate('is_in_faction_with = ROOT')}")
        + f" {negate(f'has_war_with = {tag}')} {negate(f'has_wargoal_against = {tag}')}"
    )
    focus('demand_' + suffix, f'План вторжения — {title}',
          f'Штаб выводит на карту конвои и дивизии для похода на страну {title}.',
          -2 + 2 * column, 9, 70,
          when(target_gate, f"create_wargoal = {{ type = puppet_wargoal_focus target = {tag} }}"),
          'occupation_staff', f"{fascism} {target_gate}", ai=10)

focus('civic_charter', 'Гарантии гражданской власти',
      'Кабинет Хирано закрепляет право городов подавать жалобы и следить за расходами правительства.',
      4, 7, 35, f"add_ideas = {key('civic_charter')}",
      'civil_cabinet', democratic, icon="political_pressure")
focus('trade_delegations', 'Торговые делегации в Иракуте',
      'Республиканские посланники обсуждают поставки и обслуживание судов с торговцами Иракута.',
      4, 8, 70, irakut_mission(20, 10),
      ('civic_charter', 'peace'), democratic, icon="production")
focus('british_ports', 'Согласовать маршруты с Бриттаном',
      'Лоцманы обеих стран отмечают гавани, где торговые суда могут пополнить запасы.',
      4, 9, 35, "add_equipment_to_stockpile = { type = convoy_1 amount = 40 producer = ROOT }",
      'trade_delegations', f"{democratic} country_exists = {BRT} is_in_faction_with = {BRT}", icon="production")

focus('worker_schools', 'Рабочие училища',
      'Рабочие советы устраивают вечерние занятия для новых мастеров и наладчиков.',
      6, 7, 35, f"add_ideas = {key('worker_schools')} " + adjust("industrial", 10),
      'equality', communism, icon="production")
focus('irakut_technicians', 'Технические миссии в Иракуте',
      'Данька Куро отправляет инженеров обсуждать стройки с промышленниками Иракута.',
      6, 8, 70, irakut_mission(20, 10),
      'worker_schools', communism, icon="production")
focus('soviet_designs', 'Совместное проектное бюро',
      'Проектировщики в Токомэ и Ваньграде сверяют чертежи машин для островных заводов.',
      6, 9, 35, research("industry") + " add_to_variable = { var = ktits_spec_foreign value = 5 } ktits_education_update = yes",
      ('irakut_technicians', 'soviet'),
      f"{communism} country_exists = {SOV} is_in_faction_with = {SOV}", icon="production")

# Occupation uses the game's occupied-country and occupied-state scopes, including annexed targets.
occupied = "has_resistance = yes NOT = { is_core_of = ROOT }"
occupation_gate = f"{post_coup} {settled} any_controlled_state = {{ {occupied} }}"
category("occupation", "Управление оккупированными странами",
         "Администрация Токомэ решает, как обращаться с местными элитами и какие правила ввести в занятых странах.",
         occupation_gate)
occupied_target = "event_target:ktits_black_occupied"
has_target = f"any_controlled_state = {{ {occupied} occupied_country_tag = {occupied_target} }}"
country_gate = (f"any_controlled_state = {{ {occupied} occupied_country_tag = FROM }} "
                + at("FROM", negate(flag("occupation_done")) + " " + negate(flag("occupation_pending"))))
decision("occupation", "occupation_setup", "Управление страной: [FROM.GetName]",
         "Из занятой страны поступают отчёты о местной администрации. В Токомэ готовят распоряжения новым комендантам.",
         0, at("FROM", f"{mark('occupation_pending')} save_event_target_as = ktits_black_occupied "
               f"if = {{ limit = {{ NOT = {{ is_in_array = {{ array = ROOT.{key('occupations')} value = THIS }} }} }} "
               f"add_to_array = {{ array = ROOT.{key('occupations')} value = THIS }} }}")
         + " " + fire(31),
         visible=country_gate, available=country_gate,
         target=f"target_array = occupied_countries target_non_existing = yes target_root_trigger = {{ {occupation_gate} }} target_trigger = {{ {country_gate} }}")
loc[key("occupation_law_extraction")] = "Вывоз"
loc[key("occupation_law_cooperation")] = "Сотрудничество"
loc[key("occupation_extraction_tt")] = "Комендатуры изымают сырьё и отправляют местных жителей на работы."
loc[key("occupation_cooperation_tt")] = "Местные управления восстанавливают хозяйство и ведут набор добровольцев."
event(31, "Местные элиты",
      "Чиновники и представители общин просят встречи с комендантом. Правительству предстоит решить, какое место они займут в новой администрации.",
      ("Сотрудничать с местными элитами",
       when(has_target, at(occupied_target, mark("elites_cooperate")) + " " + fire(32)), 60),
      ("Отстранить местные элиты",
       when(has_target, at(occupied_target, mark("elites_oppressed")) + " " + fire(32)), 40))


def set_law(law):
    return when(has_target, at(occupied_target,
                f"set_occupation_law_where_available = {key('occupation_law_' + law)} "
                f"{mark('occupation_done')} clr_country_flag = {key('occupation_pending')}"))


event(32, "Правила для комендатур",
      "После переговоров с местными элитами из Токомэ ждут первого распоряжения о работе комендатур.",
      ("Вывоз", set_law("extraction"), 40), ("Сотрудничество", set_law("cooperation"), 60))
laws = f"""
{key('occupation_law_extraction')} = {{
 tooltip = {key('occupation_extraction_tt')}
 visible = {{ {republic} {settled} }}
 available = {{ always = yes }}
 fallback_law = foreign_civilian_oversight
 state_modifier = {{ resistance_target = 0.15 compliance_gain = -0.035 local_resources = 0.15 local_manpower = 0.05 resistance_activity = 0.10 }}
 ai_will_do = {{ base = 0 }}
}}
{key('occupation_law_cooperation')} = {{
 tooltip = {key('occupation_cooperation_tt')}
 visible = {{ {republic} {settled} }}
 available = {{ always = yes }}
 fallback_law = foreign_civilian_oversight
 state_modifier = {{ resistance_target = -0.05 compliance_gain = 0.03 required_garrison_factor = 0.10 local_resources = -0.05 }}
 ai_will_do = {{ base = 0 }}
}}
"""
incident = "event_target:ktits_black_incident_state"
incident_active = at(incident, f"{occupied} is_controlled_by = ROOT")
extraction = "occupation_law = " + key("occupation_law_extraction")
cooperation = "occupation_law = " + key("occupation_law_cooperation")
event(33, "Кровавый день в городе",
      "После столкновения с подпольем военные части убили мирных жителей. Больницы переполнены, семьи разыскивают пропавших. Местные требуют назвать виновных.",
      ("Начать расследование", when(incident_active, "add_political_power = -25 " + at(incident, "add_resistance = -3")), 70),
      ("Скрыть отчёты", when(incident_active, at(incident, "add_resistance = 5 add_resistance_target = { amount = 5 days = 180 }")
                              + " every_neighbor_country = { " + opinion("ROOT", -5) + " }"), 30))
event(34, "Цена трудового набора",
      "Домой приходят извещения о погибших на принудительных работах. Родственники собираются у администрации, требуя остановить отправку людей.",
      ("Остановить набор и помочь семьям", when(incident_active,
       "add_political_power = -25 " + at(incident, f"set_occupation_law = {key('occupation_law_cooperation')}")), 70),
      ("Продолжить набор", when(incident_active, at(incident,
       "add_manpower = -500 add_resistance = 5 add_resistance_target = { amount = 5 days = 180 }")), 30))
event(35, "Память и восстановление",
      "На месте разрушенного квартала жители оставляют имена погибших. Новый совет просит восстановить дома и расследовать преступления.",
      ("Поддержать восстановление и расследование", when(incident_active,
       "add_political_power = -50 " + at(incident, f"set_state_flag = {{ flag = {key('rebuild')} days = 180 }}")), 70),
      ("Отклонить требования", "", 30))


def state_flag(suffix):
    return f"has_state_flag = {key(suffix)}"


def state_mark(suffix):
    return f"set_state_flag = {key(suffix)}"


def state_event(number, suffix, effect=""):
    return (f"{state_mark(suffix)} {effect} save_event_target_as = ktits_black_incident_state "
            + at("ROOT", fire(number)))


occupation_monthly = (
    "every_controlled_state = { "
    f"limit = {{ {occupied} }} "
    + when(at("OCCUPIED", flag("elites_cooperate")), "add_compliance = 1")
    + when(at("OCCUPIED", flag("elites_oppressed")), "add_resistance = 1")
    + when(extraction, f"add_to_variable = {{ var = {key('extraction_months')} value = 1 }}")
    + f" else = {{ {setvar('extraction_months', 0)} }} "
    + when(f"{negate(state_flag('mass_violence'))} resistance > 49 "
           + either(extraction, at("OCCUPIED", flag("elites_oppressed"))),
           state_event(33, "mass_violence", "add_manpower = -1000 add_resistance = 5"))
    + when(f"{extraction} {negate(state_flag('labor_deaths'))} {minimum('extraction_months', 3)}",
           state_event(34, "labor_deaths", "add_manpower = -500 add_resistance = 3"))
    + when(f"{cooperation} {negate(state_flag('recovery_offered'))} "
           + either(state_flag("mass_violence"), state_flag("labor_deaths")),
           state_event(35, "recovery_offered"))
    + when(f"{cooperation} {state_flag('rebuild')}", "add_compliance = 2")
    + " }")
occupied_array = key("occupations")
clear_lost = (
    f"for_each_scope_loop = {{ array = {occupied_array} "
    "save_event_target_as = ktits_black_cleared_occupation "
    f"if = {{ limit = {{ {at('ROOT', negate('any_controlled_state = { ' + occupied + ' occupied_country_tag = event_target:ktits_black_cleared_occupation }'))} }} "
    f"clr_country_flag = {key('occupation_done')} clr_country_flag = {key('occupation_pending')} "
    f"clr_country_flag = {key('elites_cooperate')} clr_country_flag = {key('elites_oppressed')} "
    f"{at('ROOT', at('event_target:ktits_black_cleared_occupation', 'set_occupation_law = default_law'))} "
    "} }")

saved_republic = "save_global_event_target_as = ktits_black_republic"
match_winner = f"{is_black} {at('FROM', is_black)} {either(flag('civil_war'), at('FROM', flag('civil_war')))}"
civil_winner = (
    f"{saved_republic} {mark('republic_declared')} "
    f"clr_country_flag = {key('civil_war')} set_cosmetic_tag = {key('republic')} "
    f"load_focus_tree = {{ tree = {key('focus')} keep_completed = yes }} "
    + when(gov("theology"), fire(4))
    + f" else = {{ {mark('damir_won')} {politics('fascism')} "
      f"set_popularities = {{ fascism = 50 neutrality = 50 }} "
      f"{when('has_character = ' + key('damir'), promote('damir', 'fascism_ideology'))} "
      f"else = {{ create_country_leader = {{ name = {key('damir')} ideology = fascism_ideology }} }} }}")
phase_ideas = (
    ("public_industry", f"{settled} {public} {focus_done('public_industry')}"),
    ("war_industry", f"{settled} {gov('fascism')} {focus_done('war_industry')}"),
    ("communes", f"{settled} {gov('theology')} {focus_done('temple_economy')}"),
    ("sleepy", f"{puppet} {focus_done('sleepy_island')}"),
    ("modernization", f"{gov('communism')} {focus_done('equality')}"),
    ("fog_coast", f"{not_puppet} {focus_done('coast')}"),
    ("sphere_leader", f"{sphere_active} any_allied_country = {{ is_in_faction_with = ROOT }}"),
    ("restored_court", f"{theology} {focus_done('restored_court')}"),
    ("closed_island", f"{theology} {focus_done('closed_island')}"),
    ("civic_charter", f"{democratic} {focus_done('civic_charter')}"),
    ("worker_schools", f"{communism} {focus_done('worker_schools')}"),
    ("occupation_staff", f"{fascism} {focus_done('occupation_staff')}"),
)


def maintain_idea(suffix, condition):
    iid = key(suffix)
    return (f"if = {{ limit = {{ {condition} }} {when(negate('has_idea = ' + iid), 'add_ideas = ' + iid)} }} "
            f"else = {{ {when('has_idea = ' + iid, 'remove_ideas = ' + iid)} }}")


member_idea = maintain_idea(
    "sphere_member", f"{still_republic} {negate(is_black)} is_in_faction_with = {black_target} "
    + at(black_target, sphere_active))
build_queue = []
for name, condition, kind in pending_builds:
    build_queue.append(
        when(f"{minimum(name, 1)} any_owned_state = {{ is_controlled_by = ROOT {condition} }}",
             f"random_owned_controlled_state = {{ limit = {{ {condition} }} {construct(kind, 1)} }} "
             f"add_to_variable = {{ var = {key(name)} value = -1 }}"))
day_black = ("\n".join(maintain_idea(suffix, condition) for suffix, condition in phase_ideas)
             + f"\n{key('pending_construction')} = yes\n"
             + when(f"{flag('sphere_formed')} {negate('is_faction_leader = yes')}",
                    f"clr_country_flag = {key('sphere_formed')}") + "\n" + clear_lost)
started_game = key("startup_initialized")
startup = when(
    f"country_exists = {BLK} {negate('has_global_flag = ' + started_game)}",
    f"set_global_flag = {started_game} " + at(
        BLK, f"{saved_republic} {fire(1)} country_event = {{ id = ktits_black.6 days = 35 }}"))
on_actions = f"""
on_actions = {{
 on_startup = {{ effect = {{ {startup} }} }}
 on_civil_war_end = {{ effect = {{ {when(match_winner, civil_winner)} }} }}
 on_daily = {{ effect = {{
   {when(f'{republic} {negate(flag("civil_war"))}', key("daily") + " = yes")}
   {member_idea}
 }} }}
 on_monthly = {{ effect = {{ {when(f'{republic} {occupation_gate}', key("occupation_monthly") + " = yes")} }} }}
}}
"""
effects = (
    f"{key('coup')} = {{\n{coup}\n{fire(5)}\n}}\n"
    f"{key('daily')} = {{\n{day_black}\n}}\n"
    f"{key('pending_construction')} = {{\n" + "\n".join(build_queue) + "\n}\n"
    f"{key('occupation_monthly')} = {{\n{occupation_monthly}\n}}\n")
trigger_rules = f"{key('rivalry_visible')} = {{ {still_republic} {either(*influence_checks)} }}\n"
write("common/scripted_triggers/ktits_black.txt", trigger_rules)
write("common/scripted_effects/ktits_black.txt", effects)
write("common/on_actions/ktits_black.txt", on_actions)
write("common/decisions/categories/ktits_black.txt", "\n".join(cats.values()) + "\n")
write("common/decisions/ktits_black.txt", "\n".join(f"{cid} = {{\n" + "\n".join(lines) + "\n}"
                                                   for cid, lines in decisions.items()) + "\n")
write("common/ideas/ktits_black.txt", "ideas = { country = {\n" + "\n".join(ideas) + "\n} }\n")
write("common/opinion_modifiers/ktits_black.txt", "opinion_modifiers = {\n" + "\n".join(opinions) + "\n}\n")
write("common/characters/ktits_black.txt", "characters = {\n" + "\n".join(character_source) + "\n}\n")
write("common/occupation_laws/ktits_black.txt", laws)
write("events/ktits_black.txt", "add_namespace = ktits_black\n\n" + "\n".join(events))
write("common/national_focus/ktits_black.txt", f"focus_tree = {{\n id = {key('focus')}\n"
      f" country = {{ factor = 0 modifier = {{ add = 1000 {is_black} }} }}\n"
      " default = no\n continuous_focus_position = { x = 50 y = 850 }\n"
      + "\n".join(focuses) + "\n}\n")

history, = (mod / "history/countries").glob(f"{BLK} - *.txt")
raw = history.read_bytes()
source = re.sub(r"\s*# KTITS_BLACK_BEGIN.*?# KTITS_BLACK_END\s*", "\n", raw.decode("utf-8-sig"), flags=re.S)
for block in ("set_politics", "set_popularities"):
    source = re.sub(rf"(?m)^{block}\s*=\s*\{{[^{{}}]*\}}\s*", "", source)
initial = (
    "\n# KTITS_BLACK_BEGIN\n"
    + "\n".join(f"recruit_character = {key(person)}" for person in ("sepukh", "damir", "hirano", "regents"))
    + "\n" + politics("neutrality") + "\n" + promote("sepukh", "despotism")
    + "\nset_popularities = { democratic = 15 communism = 10 neutrality = 50 fascism = 25 theology = 0 casuality = 0 }"
    + f"\nset_cosmetic_tag = {key('kingdom')}\n# KTITS_BLACK_END\n")
encoding = "utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf-8"
history.write_bytes((source.rstrip() + "\n" + initial).encode(encoding))
loc[rule_loc] = "Путь Чёрного королевства"
loc[rule_loc + "_DESC"] = "Выбор политического лагеря и дальнейшего курса Чёрной республики под управлением ИИ."
entries = []
for mode, (title, description) in rule_options.items():
    option_loc = f"KTITS_RULE_OPT_{BLK}_PATHS_{mode}"
    loc[option_loc], loc[option_loc + "_DESC"] = title, description
    kind = "default" if mode == "DEFAULT" else "option"
    achievements = "" if mode == "DEFAULT" else "allow_achievements = no"
    entries.append(
        f' {kind} = {{ name = {mode} text = "{option_loc}" desc = "{option_loc}_DESC" {achievements} }}')
write(f"common/game_rules/{rule_id}_rules.txt",
      f'{rule_id} = {{\n name = "{rule_loc}"\n group = "RULE_GROUP_AI_BEHAVIOR"\n'
      + "\n".join(entries) + "\n}\n")

for lang in ("russian", "english"):
    entries = loc.items() if lang == "russian" else [(name, L.translit(value)) for name, value in loc.items()]
    L.write_yml(str(mod / f"localisation/{lang}/ktits_black_l_{lang}.yml"), lang, entries)
print(f"Black Kingdom: {BLK}, {len(focuses)} focuses, {sum(map(len, decisions.values()))} decisions, {len(events)} events")
