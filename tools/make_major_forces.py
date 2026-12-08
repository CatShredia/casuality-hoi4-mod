"""Diversify the existing 1936 formations of the major powers."""

import argparse
from pathlib import Path
import re

from fix_vanilla_leftovers import parse
import lore_data as L


MAJOR_LORE = {"BRT", "SOY", "SVS", "TMR", "BLK", "KTY"}
BEGIN = "# BEGIN KTITS MAJOR FORCES"
END = "# END KTITS MAJOR FORCES"
ARMOR = "Light Armoured Division"
MARINES = "Marine Division"
MOUNTAIN = "Mountain Division"
SHIP_CLASSES = {
    "light_cruiser": ("cruiser", "Scout Cruiser", {
        "fixed_ship_battery_slot": "ship_light_medium_battery_1",
        "fixed_ship_fire_control_system_slot": "ship_fire_control_system_0",
        "fixed_ship_engine_slot": "cruiser_ship_engine_1",
        "fixed_ship_armor_slot": "ship_armor_cruiser_1",
    }),
    "battleship": ("heavy", "Battle Squadron", {
        "fixed_ship_battery_slot": "ship_heavy_battery_1",
        "fixed_ship_fire_control_system_slot": "ship_fire_control_system_0",
        "fixed_ship_engine_slot": "heavy_ship_engine_1",
        "fixed_ship_armor_slot": "ship_armor_bb_1",
    }),
    "submarine": ("submarine", "Patrol Submarine", {
        "fixed_ship_torpedo_slot": "ship_torpedo_sub_1",
        "fixed_ship_engine_slot": "sub_ship_engine_1",
    }),
}


def patch(path, transform):
    raw = path.read_bytes()
    initial = raw.decode("utf-8-sig").replace("\r\n", "\n")
    updated = transform(initial)
    if updated != initial:
        encoding = "utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf-8"
        newline = "\r\n" if b"\r\n" in raw else "\n"
        path.write_text(updated, encoding=encoding, newline=newline)
    return updated


def marked(text, replacement, prepend=False):
    text = re.sub(rf"(?ms)^{BEGIN}\n.*?^{END}\n\n?", "", text)
    addition = f"{BEGIN}\n{replacement.rstrip()}\n{END}\n\n"
    return addition + text if prepend else text.rstrip() + "\n\n" + addition.rstrip() + "\n"


def template(name, columns):
    units = "\n".join(f"        {unit} = {{ x = {x} y = {y} }}"
                      for x, column in enumerate(columns) for y, unit in enumerate(column))
    return f'division_template = {{\n    name = "{name}"\n    regiments = {{\n{units}\n    }}\n}}\n'


def land_oob(text, naval):
    divisions = [node for node in parse(text) if node[0] == "division" and node[4] == "units"]
    if not divisions:
        raise ValueError("Major has no starting divisions to specialize")
    count = len(divisions)
    selections = {0: ARMOR, 1: MARINES if naval else MOUNTAIN, 2: MOUNTAIN}
    if count >= 24:
        selections.update({count // 3: ARMOR, count // 2: MARINES if naval else MOUNTAIN})
    if count >= 100:
        selections[count * 2 // 3] = ARMOR
    for index, name in sorted(selections.items(), reverse=True):
        if index >= count:
            continue
        _, start, _, end, _, _ = divisions[index]
        body = re.sub(r'\bdivision_template\s*=\s*"[^"]+"', f'division_template = "{name}"', text[start:end], count=1)
        body = re.sub(r'\bstart_equipment_factor\s*=\s*[\d.]+', "start_equipment_factor = 1", body)
        text = text[:start] + body + text[end:]
    templates = template(ARMOR, (("light_armor",) * 2, ("motorized",) * 4))
    templates += template(MOUNTAIN, (("mountaineers",) * 3, ("mountaineers",) * 3))
    if naval:
        templates += template(MARINES, (("marine",) * 3, ("marine",) * 3))
    return marked(text, templates, prepend=True)


def navy_oob(text, tag, designer):
    ships = []
    for key, start, _, end, _, _ in parse(text):
        if key == "ship":
            body = text[start:end]
            if re.search(r"\bdefinition\s*=\s*destroyer\b", body) or f'version_name = "{tag} Ktits ' in body:
                ships.append((start, end, body))
    classes = ("battleship", "light_cruiser", "submarine", "light_cruiser")
    for index, (start, end, body) in reversed(list(enumerate(ships))):
        slot = index % 12
        if slot >= len(classes):
            continue
        role = classes[slot]
        hull, label, _ = SHIP_CLASSES[role]
        ship_name = re.search(r'\bname\s*=\s*"([^"]+)"', body)[1]
        equipment = f"ship_hull_{hull}_1" if designer else f"{role}_1"
        variant = f'{tag} Ktits {label}' if designer else f'{tag} Ktits {role}'
        replacement = (f'ship = {{ name = "{ship_name}" definition = {role} equipment = '
                       f'{{ {equipment} = {{ amount = 1 owner = {tag} version_name = "{variant}" }} }} }}')
        text = text[:start] + replacement + text[end:]
    return text


def history_addition(tag, naval):
    spec_tech = "tech_mountaineers = 1" + (" marines = 1" if naval else "")
    text = f"""set_technology = {{ infantry_weapons = 1 motorised_infantry = 1 {spec_tech} }}
if = {{
    limit = {{ has_dlc = "No Step Back" }}
    set_technology = {{ gwtank_chassis = 1 }}
    create_equipment_variant = {{
        name = "{tag} Light Tank"
        type = light_tank_chassis_0
        modules = {{
            main_armament_slot = tank_heavy_machine_gun
            turret_type_slot = tank_light_one_man_tank_turret
            suspension_type_slot = tank_bogie_suspension
            armor_type_slot = tank_riveted_armor
            engine_type_slot = tank_gasoline_engine
        }}
    }}
    else = {{ set_technology = {{ gwtank = 1 }} }}
}}
"""
    if not naval:
        return text
    text += """if = {
    limit = { has_dlc = "Man the Guns" }
    set_technology = { early_ship_hull_cruiser = 1 early_ship_hull_heavy = 1 early_ship_hull_submarine = 1 basic_battery = 1 basic_torpedo = 1 }
"""
    for hull, label, modules in SHIP_CLASSES.values():
        slots = " ".join(f"{slot} = {module}" for slot, module in modules.items())
        text += (f'    create_equipment_variant = {{ name = "{tag} Ktits {label}" '
                 f'type = ship_hull_{hull}_1 modules = {{ {slots} }} }}\n')
    text += "    else = {\n        set_technology = { early_light_cruiser = 1 early_battleship = 1 early_submarine = 1 }\n"
    for role in SHIP_CLASSES:
        text += f'        create_equipment_variant = {{ name = "{tag} Ktits {role}" type = {role}_1 }}\n'
    return text + "    }\n}\n"


def build(mod):
    info = L.load_mod(mod)
    tags = sorted(tag for tag, lore in info["tag2lore"].items() if lore in MAJOR_LORE)
    for tag in tags:
        country, = (mod / "history/countries").glob(f"{tag} - *.txt")
        history = country.read_text(encoding="utf-8-sig")
        units = mod / "history/units"
        fleet_paths = [units / (stem + ".txt") for stem in sorted(set(
            re.findall(r'\bset_naval_oob\s*=\s*"([^"]+)"', history)))]
        fleet_paths = [path for path in fleet_paths if re.search(r"\bship\s*=\s*\{", path.read_text(encoding="utf-8-sig"))]
        for path in fleet_paths:
            patch(path, lambda text: navy_oob(text, tag, path.stem.endswith("_mtg")))
        for stem in sorted(set(re.findall(r'\b(?:set_oob|oob)\s*=\s*"([^"]+)"', history))):
            patch(units / (stem + ".txt"), lambda text: land_oob(text, bool(fleet_paths)))
        patch(country, lambda text: marked(text, history_addition(tag, bool(fleet_paths))))
    print(f"Major forces: specialized land formations and mixed fleets for {', '.join(tags)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mod", type=Path, default=Path(L.DEFAULT_MOD))
    build(parser.parse_args().mod)
