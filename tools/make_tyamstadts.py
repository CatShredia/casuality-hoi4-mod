"""Generate occupation administrations and the postwar partition of Soy."""

import re
from pathlib import Path

from make_regional_focuses import write
from make_splits import FIXED

P = "ktits_tmr_"
SOY_PARTS = ("K12", "K13", "K14", "K15")
SOV_REGIONS = (
    ("starograd", "Тямштадт «Староград»"),
    ("ladozh", "Тямштадт «Ладожье»"),
    ("sibirtat", "Тямштадт «Сибиртат»"),
    ("kalintop", "Тямштадт «Калинтопск»"),
    ("razdol", "Тямштадт «Раздолье»"),
    ("zavod", "Тямштадт «Заводье»"),
    ("idel", "Тямштадт «Идель-Кама»"),
)
RESOURCES = (("steel", "сталь", 5), ("aluminium", "алюминий", 5),
             ("oil", "нефть", 3), ("rubber", "каучук", 3),
             ("tungsten", "вольфрам", 3), ("chromium", "хром", 3))


def build(mod, info, tags, loc):
    mod = Path(mod)
    reich, soy, deputies = (tags[key] for key in ("TMR", "SOY", "FDP"))
    sov = "MAK"
    states = info["states"]
    original = lambda tag: {sid for sid, state in states.items() if state["owner"] == tag and state["provs"]}
    soy_original = original(soy)
    soy_parts = {}
    for tag in SOY_PARTS:
        soy_parts[tag] = {sid for sid in soy_original if re.search(
            rf"\badd_core_of\s*=\s*{tag}\b", Path(states[sid]["file"]).read_text(encoding="utf-8-sig", errors="ignore"))}
        if not soy_parts[tag]:
            raise ValueError(f"missing original Soy core states for {tag}; run make_splits.py first")
    all_parts = set().union(*soy_parts.values())
    if sum(map(len, soy_parts.values())) != len(all_parts):
        raise ValueError("Soy puppet regions overlap")
    soy_parts[soy] = soy_original - all_parts
    if not soy_parts[soy]:
        raise ValueError("Soy rump has no original states")

    sov_original = original(sov)
    fixed = [set(group) & sov_original for group in FIXED[sov]]
    if any(not region for region in fixed):
        raise ValueError("missing original Soviet administration region")
    regions = {"deputies": ("Тямштадт «Депутатский округ»", original(deputies), "fdp_admin")}
    for (key, name), region in zip(SOV_REGIONS, fixed):
        regions[key] = (name, region, "sov_admin")
    sov_rump = sov_original - set().union(*fixed)
    regions["russian"] = ("Тямштадт «Росский округ»", sov_rump, "sov_admin")
    if any(not ids for _, ids, _ in regions.values()):
        raise ValueError("empty Tyamstadt region")

    def eligible(ids):
        return " ".join(f"{sid} = {{ is_owned_by = {reich} is_controlled_by = {reich} }}" for sid in sorted(ids))

    for tag in (soy, deputies, sov):
        loc[P + "cap_" + tag + "_tt"] = "Страна капитулировала"
    on_cap = "on_actions = {\n on_capitulation = { effect = {\n" + "".join(
        f"  if = {{ limit = {{ original_tag = {tag} country_exists = {reich} }} {reich} = {{ set_country_flag = {P}cap_{tag} }} }}\n"
        for tag in (soy, deputies, sov)) + " } }\n}\n"
    write(mod, f"common/on_actions/{P}tyamstadts.txt", on_cap)

    loc[P + "occupation_category"] = "Тямштадты и послевоенное управление"
    loc[P + "occupation_category_desc"] = "Администрации действуют в принадлежащих Рейху подконтрольных округах. Решения добычи усиливают разработку месторождений, но повышают сопротивление."
    write(mod, f"common/decisions/categories/{P}occupation.txt", f"""{P}occupation_category = {{
 icon = generic_propaganda
 picture = GFX_decision_cat_picture_generic_border_conflicts
 visible = {{ original_tag = {reich} has_completed_focus = {P}foreign_expansion }}
}}
""")
    out = f"{P}occupation_category = {{\n"
    state_flags = []
    upkeep = f"{P}tyamstadt_update = {{\n"
    for key, name, ids, focus in ((key, *data) for key, data in regions.items()):
        sf, cf = P + "state_" + key, P + "admin_" + key
        state_flags.append(sf)
        loc[cf] = "Учредить " + name
        loc[cf + "_desc"] = "Гражданская администрация получает полномочия в подконтрольных Рейху штатах этого округа."
        out += (f" {cf} = {{\n  icon = generic_propaganda\n  visible = {{ has_completed_focus = {P}foreign_{focus} }}\n"
                f"  available = {{ NOT = {{ has_country_flag = {cf} }} OR = {{ {eligible(ids)} }} }}\n"
                f"  cost = 75\n  fire_only_once = yes\n  complete_effect = {{ set_country_flag = {cf} {P}tyamstadt_update = yes }}\n"
                f"  ai_will_do = {{ factor = 1 }}\n }}\n")
        upkeep += f" if = {{ limit = {{ has_country_flag = {cf} }}\n" + "".join(
            f"  if = {{ limit = {{ {sid} = {{ is_owned_by = {reich} is_controlled_by = {reich} }} }} {sid} = {{ set_state_flag = {sf} }} }}\n"
            for sid in sorted(ids)) + " }\n"
    upkeep += "}\n"
    write(mod, f"common/scripted_effects/{P}tyamstadts.txt", upkeep)
    write(mod, f"common/on_actions/{P}tyamstadt_update.txt", f"on_actions = {{ on_monthly = {{ effect = {{ if = {{ limit = {{ original_tag = {reich} }} {P}tyamstadt_update = yes }} }} }} }}\n")

    flags = " ".join(f"has_state_flag = {sf}" for sf in state_flags)
    for resource, name, amount in RESOURCES:
        key = P + "extract_" + resource
        loc[key] = "Добыча: " + name
        loc[key + "_desc"] = (f"Администрация направляет рабочих на действующие месторождения: +{amount} ед. ресурса на 180 дней. "
                              "В штате с действующим сопротивлением оно увеличится на 3 пункта.")
        valid = f"is_owned_by = ROOT is_controlled_by = ROOT OR = {{ {flags} }} has_resources_amount = {{ resource = {resource} amount > 0 }}"
        out += (f" {key} = {{\n  icon = generic_propaganda\n  visible = {{ OR = {{ "
                + " ".join(f"has_country_flag = {P}admin_{k}" for k in regions) + " } }\n"
                f"  available = {{ any_owned_state = {{ {valid} }} }}\n  cost = 50\n  days_re_enable = 180\n  fire_only_once = no\n"
                f"  complete_effect = {{ random_owned_controlled_state = {{ limit = {{ {valid} }} "
                f"add_resource = {{ type = {resource} amount = {amount} days = 180 }} "
                "if = { limit = { has_resistance = yes } add_resistance = 3 } } }\n"
                "  ai_will_do = { factor = 1 }\n }\n")

    loc[P + "divide_soy"] = "Разделить Соевую Республику"
    loc[P + "divide_soy_desc"] = "Рейх создаёт отдельные подчинённые правительства в тех соевых регионах, которые он удерживает."
    options = " ".join(f"AND = {{ NOT = {{ country_exists = {tag} }} OR = {{ {eligible(ids)} }} }}" for tag, ids in soy_parts.items())
    out += (f" {P}divide_soy = {{\n  icon = generic_propaganda\n  visible = {{ has_completed_focus = {P}foreign_soy_division }}\n"
            f"  available = {{ OR = {{ {options} }} }}\n  cost = 100\n  days_re_enable = 30\n  fire_only_once = no\n  complete_effect = {{\n")
    for tag, ids in soy_parts.items():
        out += f"   if = {{ limit = {{ NOT = {{ country_exists = {tag} }} OR = {{ {eligible(ids)} }} }}\n"
        out += "".join(f"    if = {{ limit = {{ {sid} = {{ is_owned_by = {reich} is_controlled_by = {reich} }} }} {tag} = {{ transfer_state = {sid} }} }}\n" for sid in sorted(ids))
        out += f"    if = {{ limit = {{ country_exists = {tag} }} puppet = {{ target = {tag} end_wars = no }} }}\n   }}\n"
    out += "  }\n  ai_will_do = { factor = 1 }\n }\n}\n"
    write(mod, f"common/decisions/{P}occupation.txt", out)
    return {"regions": regions, "soy_parts": soy_parts}
