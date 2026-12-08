"""Extend the bespoke focus trees and render their reference tables."""

import argparse
import re
from pathlib import Path

import country_focus_expansion_data as DATA
from brittan_focus_layout import CORE as BRITTAN_CORE, TRACKS as BRITTAN_TRACKS
import lore_data as L


BEGIN = "# BEGIN KTITS FOCUS EXPANSIONS"
END = "# END KTITS FOCUS EXPANSIONS"
SETS = (
    ("brt", "Бриттан", "ktits_regional_brt_", DATA.BRITTAN, 9, 1),
    ("black", "Чёрная Республика", "ktits_black_f_", DATA.BLACK, 0, 0),
    ("dmk", "Дмитровское княжество", "ktits_regional_dmk_", DATA.DMITROV, 99, 13),
    ("trv", "Травинная Федерация", "ktits_regional_trv_", DATA.TRAVINNAYA, 99, 13),
    ("mln", "Ирракия", "ktits_mln_", DATA.IRRAKIA, 99, 13),
    ("ame", "Иракиккистан", "ktits_ame_", DATA.IRAKIKKISTAN, 99, 13),
)

# Positions start below the corresponding branches of ktits_black.txt.
BLACK_TRACKS = (
    (29, 2, "allies_build_infantry", ""),
    (23, 4, "production", ""),
    (17, 4, "production", ""),
    (19, 3, "production", ""),
    (11, 4, "production", "OR = { has_government = democratic has_government = communism }"),
    (15, 4, "production", "has_government = theology"),
    (25, 3, "defence", ""),
    (13, 4, "production", "has_government = fascism"),
)

REWARDS = {
    "P": ("25 политической власти", "add_political_power = 25"),
    "S": ("+3 п. п. стабильности", "add_stability = 0.03"),
    "W": ("+3 п. п. поддержки войны", "add_war_support = 0.03"),
    "A": ("15 опыта армии", "army_experience = 15"),
    "N": ("15 опыта флота", "navy_experience = 15"),
    "F": ("15 опыта авиации", "air_experience = 15"),
    "V": ("25 конвоев", "add_equipment_to_stockpile = { type = convoy_1 amount = 25 producer = ROOT }"),
    "G": ("400 единиц пехотного снаряжения", "add_equipment_to_stockpile = { type = infantry_equipment_1 amount = 400 producer = ROOT }"),
}
TECH = {
    "E": ("промышленность", "industry"),
    "T": ("пехотное оружие", "infantry_weapons"),
    "R": ("артиллерия", "artillery"),
    "Q": ("эсминцы", "mio_cat_tech_all_destroyer_and_modules"),
    "L": ("истребители", "light_fighter"),
}
BUILDINGS = {
    "C": ("гражданская фабрика", "industrial_complex"),
    "M": ("военный завод", "arms_factory"),
    "D": ("верфь в прибрежном штате", "dockyard"),
    "I": ("инфраструктура", "infrastructure"),
}


def reward(code, fid):
    if code in REWARDS:
        return REWARDS[code]
    if code in TECH:
        name, category = TECH[code]
        return (f"разовый бонус +50 % к исследованию ({name})",
                f"add_tech_bonus = {{ name = {fid} bonus = 0.5 uses = 1 category = {category} }}")

    name, building = BUILDINGS[code]
    valid = "is_controlled_by = ROOT"
    if code == "D":
        valid += " is_coastal = yes"
    if code == "I":
        valid += " free_building_slots = { building = infrastructure size > 0 include_locked = no }"
    slot = "" if code == "I" else "add_extra_state_shared_building_slots = 1"
    return (
        f"+1 {name} в подходящем своём штате, иначе +15 ПВ",
        f"if = {{ limit = {{ any_owned_state = {{ {valid} }} }} "
        f"random_owned_controlled_state = {{ limit = {{ {valid} }} {slot} "
        f"add_building_construction = {{ type = {building} level = 1 instant_build = yes }} }} }} "
        "else = { add_political_power = 15 }",
    )


def generate():
    docs = ["# Дополнительные национальные фокусы",
            "В таблицах перечислены дополнительные цепочки действующих деревьев. "
            "Все названия и эффекты здесь предложены для проекта. Длительность каждого фокуса — 35 дней."]
    loc, groups = {}, {}
    for country, name, prefix, tracks, left, top in SETS:
        docs.append(f"## {name}")
        focuses = groups.setdefault(country, [])
        for column, (root, context, entries) in enumerate(tracks):
            parent = prefix + root
            x, first_y, icon = left + 2 * column, top, "production"
            condition = ""
            if country == "brt":
                x, icon = BRITTAN_TRACKS[column]
                first_y = BRITTAN_CORE[root][1] + 1
            elif country == "black":
                x, first_y, icon, condition = BLACK_TRACKS[column]
            availability = f"\t\tavailable = {{ {condition} }}\n" if condition else ""
            labels = [f'r["{parent}"]']
            rows = ["| Фокус | Предпосылка | Эффект |", "|---|---|---|"]
            prerequisite = f"`{parent}`"
            for row, (title, code) in enumerate(entries):
                fid = f"ktits_{'black_f' if country == 'black' else country}_exp_{column + 1}_{row + 1}"
                result, effect = reward(code, fid)
                loc[fid] = title
                loc[fid + "_desc"] = f"{context} В следующую смету включают проект «{title}»."
                labels.append(f'n{row}["{title}"]')
                rows.append(f"| {title} | {prerequisite} | {result} |")
                focuses.append(
                    f"\tfocus = {{\n\t\tid = {fid}\n\t\ticon = GFX_goal_generic_{icon}\n"
                    f"\t\tx = {x}\n\t\ty = {first_y + row}\n\t\tcost = 5\n"
                    f"\t\tprerequisite = {{ focus = {parent} }}\n{availability}\t\tai_will_do = {{ factor = 4 }}\n"
                    f"\t\tcompletion_reward = {{ {effect} }}\n\t}}"
                )
                parent, prerequisite = fid, title
            docs.append(f"### {entries[0][0]}\n\n{context}\n\n"
                        "```mermaid\nflowchart TD\n    " + " --> ".join(labels) + "\n```\n\n"
                        + "\n".join(rows))
    return groups, loc, "\n\n".join(docs) + "\n"


def append(path, focuses, *, black=False):
    original = path.read_text(encoding="utf-8-sig", newline="")
    nl = "\r\n" if "\r\n" in original else "\n"
    if black:
        focuses = [re.sub(r"(?m)^(\t\tx = \d+)\n\t\ty = (\d+)\n\t\tcost = (\d+)$",
                           r"\1 y = \2 cost = \3", focus) for focus in focuses]
    chunk = "\n".join((BEGIN, *focuses, END, "")).replace("\n", nl)
    pattern = rf"(?ms)^{BEGIN}\r?\n.*?^{END}\r?\n"
    updated, count = re.subn(pattern, lambda _: chunk, original, count=1)
    if not count:
        insertion = original.rindex("}")
        updated = original[:insertion] + chunk + original[insertion:]
    path.write_text(updated, encoding="utf-8", newline="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mod", type=Path, default=Path(L.DEFAULT_MOD))
    parser.add_argument("--write-docs", action="store_true")
    args = parser.parse_args()
    groups, loc, docs = generate()
    if args.write_docs:
        (L.REPO / "docs/focuses/Expanded-National-Focuses.md").write_text(docs, encoding="utf-8")
    else:
        folder = args.mod / "common/national_focus"
        append(folder / "generic.txt", [focus for name, group in groups.items() if name != "black" for focus in group])
        append(folder / "ktits_black.txt", groups["black"], black=True)
        for lang in ("russian", "english"):
            path = args.mod / f"localisation/{lang}/ktits_focus_expansions_l_{lang}.yml"
            entries = [(key, value if lang == "russian" else L.translit(value)) for key, value in loc.items()]
            L.write_yml(str(path), lang, entries)
        print("Additional national focuses:", ", ".join(f"{name} +{len(group)}" for name, group in groups.items()))
