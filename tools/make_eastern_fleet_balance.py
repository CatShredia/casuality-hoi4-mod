"""Set Kytai's 1936 industry and size its fleet against the Black Republic."""
import argparse
from collections import Counter
import re
from pathlib import Path

from fix_vanilla_leftovers import parse
import lore_data as L
from make_major_forces import patch
from make_saraykum_balance import reduce_factories, state_factories

AFR_INDUSTRY = {
    4: {"industrial_complex": 3, "arms_factory": 2, "dockyard": 1},
    156: {"industrial_complex": 1, "arms_factory": 1},
    243: {"industrial_complex": 2, "arms_factory": 1},
}
BLACK_DOCKYARDS = {646: 4, 647: 4, 651: 5, 659: 2}

# Black Republic: second-largest fleet, behind Brittan.
BLACK_SHIPS = {
    False: {"destroyer": 48, "submarine": 25, "light_cruiser": 10,
            "heavy_cruiser": 7, "battleship": 4, "carrier": 1},
    True: {"destroyer": 47, "submarine": 25, "light_cruiser": 10,
           "heavy_cruiser": 7, "battleship": 4, "battle_cruiser": 1, "carrier": 1},
}
AFR_SHIPS = {"destroyer": 12, "submarine": 3, "light_cruiser": 3, "battleship": 1}
EXTRA_CLASSES = {
    "heavy_cruiser": ("ship_hull_cruiser_1", "heavy_cruiser_1", "TC",
                      "fixed_ship_battery_slot = ship_medium_battery_1 fixed_ship_engine_slot = cruiser_ship_engine_1 "
                      "fixed_ship_armor_slot = ship_armor_cruiser_1 fixed_ship_fire_control_system_slot = ship_fire_control_system_0"),
    "battle_cruiser": ("ship_hull_heavy_1", None, "LC",
                       "fixed_ship_battery_slot = ship_heavy_battery_1 fixed_ship_engine_slot = heavy_ship_engine_1 "
                       "fixed_ship_armor_slot = ship_armor_bc_1 fixed_ship_fire_control_system_slot = ship_fire_control_system_0"),
    "carrier": ("ship_hull_carrier_1", "carrier_1", "AV",
                "fixed_ship_engine_slot = carrier_ship_engine_1 fixed_ship_deck_slot_1 = ship_deck_space "
                "fixed_ship_deck_slot_2 = ship_deck_space"),
}
DOCKYARD_LINE = re.compile(r"(?m)^([ \t]*dockyard[ \t]*=[ \t]*)\d+")
BEGIN = "# BEGIN KTITS EASTERN FLEET"
END = "# END KTITS EASTERN FLEET"


def force_counts(text):
    return Counter(re.findall(r"\bdefinition\s*=\s*(\w+)", text))


def variants(text, tag):
    text = re.sub(rf"(?ms)^{BEGIN}\n.*?^{END}\n?", "", text)
    text = re.sub(r"\n{3,}(?=# BEGIN KTITS MAJOR FORCES)", "\n\n", text)
    designer, legacy = [], []
    for role, (hull, equipment, code, modules) in EXTRA_CLASSES.items():
        name = f"{tag} {code}"
        designer.append(f'create_equipment_variant = {{ name = "{name}" type = {hull} modules = {{ {modules} }} }}')
        if equipment:
            legacy.append(f'create_equipment_variant = {{ name = "{name}" type = {equipment} }}')
    return (text.rstrip() + f"\n\n{BEGIN}\n"
            'if = {\n    limit = { has_dlc = "Man the Guns" }\n'
            "    set_technology = { early_ship_hull_carrier = 1 basic_battery = 1 }\n    "
            + "\n    ".join(designer) + "\n    else = {\n"
            "        set_technology = { early_heavy_cruiser = 1 early_carrier = 1 }\n        "
            + "\n        ".join(legacy) + f"\n    }}\n}}\n{END}\n")


def update_industry(text, tag, sid):
    node = state_factories(text)
    if node is None:
        if sid in (AFR_INDUSTRY if tag == "AFR" else BLACK_DOCKYARDS):
            raise ValueError(f"{tag}: missing starting buildings in state {sid}")
        return text
    _, _, start, end, _, _ = node
    if tag != "AFR":
        limit = BLACK_DOCKYARDS.get(sid, 0)
        body, count = DOCKYARD_LINE.subn(lambda m: m[1] + str(limit), text[start:end])
        if limit and count != 1:
            raise ValueError(f"{tag}: expected one existing dockyard entry in state {sid}")
        return text[:start] + body + text[end:]
    plan = AFR_INDUSTRY.get(sid, {})
    updated = reduce_factories(text, {k: v for k, v in plan.items() if k != "dockyard"})
    _, _, start, end, _, _ = state_factories(updated)
    body = DOCKYARD_LINE.sub(lambda m: m[1] + str(plan.get("dockyard", 0)), updated[start:end])
    return updated[:start] + body + updated[end:]


def oob(text, tag, designer, plan, port):
    prototypes = {}
    for key, start, _, end, _, _ in parse(text):
        if key == "ship":
            body = text[start:end]
            role = re.search(r"\bdefinition\s*=\s*(\w+)", body)[1]
            if role in {"destroyer", "submarine", "light_cruiser", "battleship"} and role not in prototypes:
                prototypes[role] = re.search(r"\bequipment\s*=\s*(\{[^{}]+\{[^{}]+\}\s*\})", body)[1]
    stacks = [[], [], []]
    for role, amount in plan.items():
        if role in EXTRA_CLASSES:
            hull, legacy, code, _ = EXTRA_CLASSES[role]
            model = hull if designer else legacy
            equipment = f'{{ {model} = {{ amount = 1 owner = {tag} version_name = "{tag} {code}" }} }}'
        else:
            equipment = prototypes[role]
        for index in range(amount):
            target = 2 if role == "submarine" else index % 2
            stacks[target].append(f'            ship = {{ name = "{tag} {role} {index + 1}" definition = {role} equipment = {equipment} }}')
    fleet = [f'    fleet = {{ name = "{tag} Flotilla" naval_base = {port}']
    for label, ships in zip(("1st Squadron", "2nd Squadron", "Submarine Squadron"), stacks):
        fleet.extend([f'        task_force = {{ name = "{tag} {label}" location = {port}', *ships, "        }"])
    fleet.append("    }")
    _, start, _, end, _, _ = next(node for node in parse(text) if node[0] == "units" and node[5] == 0)
    return text[:start] + "units = {\n" + "\n".join(fleet) + "\n}" + text[end:]


def build(mod):
    info = L.load_mod(mod)
    black, = (tag for tag, lore in info["tag2lore"].items() if lore == "BLK")
    for tag in ("AFR", black):
        plan = AFR_INDUSTRY if tag == "AFR" else BLACK_DOCKYARDS
        owned = {sid: state for sid, state in info["states"].items() if state["owner"] == tag}
        if not plan.keys() <= owned.keys():
            raise ValueError(f"{tag}: industrial states changed")
        for sid, state in owned.items():
            patch(Path(state["file"]), lambda text: update_industry(text, tag, sid))
        history, = (mod / "history/countries").glob(f"{tag} - *.txt")
        source = history.read_text(encoding="utf-8-sig")
        for stem in sorted(set(re.findall(r'\bset_naval_oob\s*=\s*"([^"]+)"', source))):
            path = mod / "history/units" / (stem + ".txt")
            designer = stem.endswith("_mtg")
            ships = AFR_SHIPS if tag == "AFR" else BLACK_SHIPS[designer]
            baseline = path.read_text(encoding="utf-8-sig")
            port = int(re.search(r"\bnaval_base\s*=\s*(\d+)", baseline)[1])
            patch(path, lambda text: oob(text, tag, designer, ships, port))
        if tag == black:
            patch(history, lambda text: variants(text, tag))
    print("Eastern industry and fleets: AFR 19 ships/6 civilian factories/4 military factories/1 dockyard; "
          f"{black} 95 ships/15 dockyards")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mod", type=Path, default=Path(L.DEFAULT_MOD))
    build(parser.parse_args().mod)
