"""Extend the generic tree for Brittan, Travinnaya and Dmitrov."""

import argparse
import re
from pathlib import Path

import lore_data as L
from kytai_irakut_data import KYT
from brittan_focus_layout import CORE as BRITTAN_CORE


P = "ktits_regional"
BEGIN = "# BEGIN KTITS REGIONAL FOCUSES"
END = "# END KTITS REGIONAL FOCUSES"
CAPITAL = "capital_scope = { is_owned_and_controlled_by = ROOT }"


def factory(kind):
    return (
        "capital_scope = { if = { limit = { is_owned_and_controlled_by = ROOT } "
        "add_extra_state_shared_building_slots = 1 "
        f"add_building_construction = {{ type = {kind} level = 1 instant_build = yes }} }} }}"
    )


def convoys(amount):
    return f"add_equipment_to_stockpile = {{ type = convoy_1 amount = {amount} producer = ROOT }}"


def focus_text(doc, section=""):
    source = (L.REPO / "docs/focuses" / doc).read_text(encoding="utf-8")
    if section:
        source = source.split(f"## {section}\n", 1)[1].split("\n## ", 1)[0]
    return {name.strip(): (int(days), description.strip()) for name, days, description in
            re.findall(r"(?m)^\| ([^|]+) \| (\d+) \| ([^|]+) \|", source)}


def write(mod, rel, body):
    path = mod / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8", newline="\n")


def build(mod):
    info = L.load_mod(mod)
    tags = {lore: tag for tag, lore in info["tag2lore"].items()}
    dmk, brt, trv = (tags[key] for key in ("DMK", "BRT", "TRV"))
    colonies = tuple(tags[key] for key in ("LED", "IRR", "IRK", "CEY"))
    colony_present = "OR = { " + " ".join(
        f"{tag} = {{ is_subject_of = ROOT }}" for tag in colonies
    ) + " }"
    colony_opinion = " ".join(
        f"if = {{ limit = {{ {tag} = {{ is_subject_of = ROOT }} }} "
        f"add_opinion_modifier = {{ target = {tag} modifier = {P}_imperial_links }} }}"
        for tag in colonies
    )
    sections = (
        ("dmk", dmk, "Dmitrov-Principality-Focus-Tree.md", "Господство над Востоком", (
            ("east", "Восточное господство", None, 104, 7, "add_political_power = 50", ""),
            ("kushtun", "Подчинить Куштун", "east", 102, 8, "army_experience = 10", "is_subject = no"),
            ("steppe", "Порядок в степях", "kushtun", 102, 9, "add_war_support = 0.05", "is_subject = no"),
            ("dominion", "Повелители Востока", "steppe", 102, 10, "add_political_power = 50", "is_subject = no"),
            ("arsenal", "Ордабадские арсеналы", "east", 106, 8, factory("arms_factory"), CAPITAL),
            ("ports", "К дальним портам", "dominion", 100, 11, "navy_experience = 15", "is_subject = no"),
            ("soviet", "Вызов Советскому Союзу", "dominion", 104, 11, "add_war_support = 0.05", "is_subject = no"),
        )),
        ("brt", brt, "Brittan-Focus-Tree.md", "", (
            ("course", "Держать курс", None, 104, 7, "add_political_power = 50", ""),
            ("empire", "Имперские связи", "course", 101, 8, f"add_stability = 0.05 {colony_opinion}", ""),
            ("imports", "Колониальные поставки", "empire", 101, 9, factory("industrial_complex"), f"{CAPITAL} {colony_present}"),
            ("defence", "Оборона Брутта", "course", 104, 8, "army_experience = 10 add_war_support = 0.05", ""),
            ("factories", "Резервные заводы", "defence", 104, 9, factory("arms_factory"), CAPITAL),
            ("industry", "Промышленное перевооружение", "factories", 104, 10,
             f"add_tech_bonus = {{ name = {P}_brt_industry bonus = 0.5 uses = 1 category = industry }}", ""),
            ("routes", "Охрана торговых путей", "course", 107, 8, convoys(20), ""),
            ("escorts", "Эскорт конвоев", "routes", 107, 9, f"navy_experience = 15 {convoys(20)}", ""),
        )),
        ("trv", trv, "Travinnaya-Federation-Focus-Tree.md", "", (
            ("council", "Совет трёх островов", None, 104, 7, "add_political_power = 50", ""),
            ("grass", "Заготовка Травы", "council", 102, 8, "add_stability = 0.05", ""),
            ("storage", "Склады Травопорта", "grass", 102, 9, factory("industrial_complex"), CAPITAL),
            ("exports", "Экспорт Травы", "storage", 102, 10, f"{factory('industrial_complex')} {convoys(30)}", CAPITAL),
            ("routes", "Рейсы между островами", "council", 106, 8, convoys(30), ""),
            ("patrol", "Сторожевые корабли", "routes", 106, 9, "navy_experience = 15 add_war_support = 0.05", ""),
            ("independent", "Самостоятельный курс", "patrol", 106, 10, "add_political_power = 75 add_stability = 0.05", "is_subject = no"),
        )),
    )
    loc = {}
    focuses = []
    for country, tag, doc, section, data in sections:
        descriptions = focus_text(doc, section)
        prefix = f"{P}_{country}_"
        for key, name, parent, x, y, reward, available in data:
            fid = prefix + key
            days, desc = descriptions[name]
            loc[fid], loc[fid + "_desc"] = name, desc
            gate = f"prerequisite = {{ focus = {prefix + parent} }}" if parent else f"allow_branch = {{ original_tag = {tag} }}"
            icon = "political_pressure"
            if country == "brt":
                x, y, icon = BRITTAN_CORE[key]
            focuses.append(
                f"\tfocus = {{\n\t\tid = {fid}\n\t\ticon = GFX_goal_generic_{icon}\n"
                f"\t\tx = {x}\n\t\ty = {y}\n\t\tcost = {days // 7}\n\t\t{gate}\n"
                f"\t\tavailable = {{ original_tag = {tag} {available} }}\n"
                f"\t\tcompletion_reward = {{ {reward} }}\n\t\tai_will_do = {{ factor = 12 }}\n\t}}"
            )

    tree = mod / "common/national_focus/generic.txt"
    original = tree.read_text(encoding="utf-8", newline="")
    nl = "\r\n" if "\r\n" in original else "\n"
    content = "\n".join((BEGIN, *focuses, END, "")).replace("\n", nl)
    previous = re.compile(rf"(?ms)^{BEGIN}\r?\n.*?^{END}\r?\n")
    updated, count = previous.subn(lambda _: content, original, count=1)
    if not count:
        end = original.rindex("}")
        updated = original[:end] + content + original[end:]
    tree.write_text(updated, encoding="utf-8", newline="")

    write(mod, f"common/opinion_modifiers/{P}.txt",
          f"opinion_modifiers = {{ {P}_imperial_links = {{ value = 25 }} }}\n")
    loc[P + "_imperial_links"] = "Имперские связи"
    category = P + "_eastern_claims"
    loc[category] = "Господство над Востоком"
    loc[category + "_desc"] = "Ордабадский совет рассматривает доклады о восточных дорогах, перевалах и столицах."
    write(mod, f"common/decisions/categories/{P}.txt", f"""{category} = {{
    icon = generic_propaganda
    visible = {{ original_tag = {dmk} has_completed_focus = {P}_dmk_kushtun }}
}}
""")
    decisions = []
    for stage, targets in (
        ("kushtun", (tags["KZZ"],)),
        ("steppe", (tags["SRK"], tags["MGN"], "X10")),
        ("dominion", (tags["CLB"], *KYT)),
        ("ports", tuple(tags[key] for key in ("IRR", "IRK", "MUS", "TRV", "BLK"))),
        ("soviet", (tags["SVS"],)),
    ):
        for tag in targets:
            key = f"{P}_dmk_demand_{tag.lower()}"
            loc[key] = f"Предъявить требование: [{tag}.GetName]"
            loc[key + "_desc"] = (
                f"В Ордабаде изучают дороги и пограничные донесения о державе [{tag}.GetName], прежде чем потребовать её подчинения."
            )
            previous_war = f"""NOT = {{
                has_war_with = {tag}
                is_in_faction_with = {tag}
                has_non_aggression_pact_with = {tag}
                has_truce_with = {tag}
                has_wargoal_against = {tag}
            }}"""
            eligibility = f"country_exists = {tag} {tag} = {{ is_subject = no }} is_subject = no {previous_war}"
            if stage == "kushtun":
                eligibility += " NOT = { has_country_flag = ktits_dmk_negotiating }"
            decisions.append(f"""    {key} = {{
        cost = 50
        fire_only_once = yes
        visible = {{ has_completed_focus = {P}_dmk_{stage} }}
        available = {{ {eligibility} }}
        complete_effect = {{
            if = {{
                limit = {{ {eligibility} }}
                create_wargoal = {{ type = puppet_wargoal_focus target = {tag} }}
            }}
        }}
        ai_will_do = {{ factor = 4 modifier = {{ factor = 0 has_war = yes }} }}
    }}""")
    write(mod, f"common/decisions/{P}.txt", f"{category} = {{\n" + "\n".join(decisions) + "\n}\n")

    events, startup = [], []
    for number, (tag, title, desc) in enumerate((
        (dmk, "Карты Ордабада", "Князь Сидоров собирает совет. На столе лежат карты перевалов, степных дорог и восточных столиц."),
        (brt, "Утро в Большом Джоне", "Из портов присылают отчёты о новых грузах. Джон Бульдог собирает кабинет, чтобы обсудить оборону Брутта и дела колоний."),
        (trv, "Суда у Травопорта", "Купцы ждут груз Травы, а делегаты островов обсуждают, как сохранить морские пути и самостоятельность Федерации."),
    ), 1):
        eid = f"{P}.{number}"
        loc.update({eid + ".t": title, eid + ".d": desc, eid + ".a": "Созвать совет"})
        events.append(f"""country_event = {{
    id = {eid}
    title = {eid}.t
    desc = {eid}.d
    is_triggered_only = yes
    fire_only_once = yes
    option = {{ name = {eid}.a }}
}}""")
        startup.append(f"{tag} = {{ country_event = {{ id = {eid} }} }}")
    write(mod, f"events/{P}.txt", f"add_namespace = {P}\n\n" + "\n\n".join(events) + "\n")
    write(mod, f"common/on_actions/{P}.txt",
          "on_actions = { on_startup = { effect = {\n" + "\n".join(startup) + "\n} } }\n")
    for lang in ("russian", "english"):
        entries = [(key, value if lang == "russian" else L.translit(value)) for key, value in loc.items()]
        L.write_yml(str(mod / f"localisation/{lang}/{P}_l_{lang}.yml"), lang, entries)
    print(f"Regional focuses: {len(focuses)} focuses, {len(decisions)} eastern decisions")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mod", type=Path, default=Path(L.DEFAULT_MOD))
    build(parser.parse_args().mod)
