"""Provision a starter air wing and a valid home airfield for each active country."""

import argparse
import re
from pathlib import Path

from fix_vanilla_leftovers import parse
import lore_data as L


BEGIN = "# BEGIN KTITS STARTING AIR"
END = "# END KTITS STARTING AIR"
MAJOR_AIR = {"BRT", "SOY", "SVS", "TMR", "BLK"}
REGIONAL_AIR = {"KTY", "TRV", "CLB", "IRR", "IRK", "FDP", "SVA"}


def airfield(state):
    buildings = next((node for node in parse(state) if node[0] == "buildings" and node[4] == "history"), None)
    if buildings is None:
        return 0
    _, _, opening, end, _, _ = buildings
    match = re.search(r"\bair_base\s*=\s*(\d+)", state[opening:end])
    return int(match[1]) if match else 0


def ensure_airfield(state):
    buildings = next((node for node in parse(state) if node[0] == "buildings" and node[4] == "history"), None)
    if buildings:
        opening, end = buildings[2:4]
        body = state[opening:end]
        body, replacements = re.subn(r"(\bair_base\s*=\s*)0\b", r"\g<1>1", body, count=1)
        if not replacements:
            body = body[:1] + "\n\t\t\tair_base = 1\n" + body[1:]
        return state[:opening] + body + state[end:]
    history = next(node for node in parse(state) if node[0] == "history" and node[4] == "state")
    insertion = history[2] + 1
    return state[:insertion] + "\n\t\tbuildings = { air_base = 1 }\n" + state[insertion:]


def build(mod):
    info = L.load_mod(mod)
    state_text = {
        sid: Path(state["file"]).read_text(encoding="utf-8-sig")
        for sid, state in info["states"].items()
    }
    slots = set()
    for line in (mod / "map/buildings.txt").read_text(encoding="utf-8-sig").splitlines():
        parts = line.split(";")
        if len(parts) == 7 and parts[0].isdigit() and parts[1] == "air_base":
            slots.add(int(parts[0]))
    countries = {state["owner"] for state in info["states"].values() if state["owner"]}
    counts = {}
    for tag in sorted(countries):
        country_files = list((mod / "history/countries").glob(f"{tag} - *.txt"))
        if len(country_files) != 1:
            raise ValueError(f"{tag}: expected exactly one starting history file")
        country = country_files[0]
        raw = country.read_bytes()
        history = raw.decode("utf-8-sig")
        capital = re.search(r"(?m)^\s*capital\s*=\s*(\d+)", history)
        capital = int(capital[1]) if capital else None
        owned = [sid for sid, state in info["states"].items()
                 if state["owner"] == tag and sid in slots
                 and not re.search(r"(?m)^\s*impassable\s*=\s*yes", state_text[sid])]
        if not owned:
            print(f"Starting air: {tag} has no owned airfield placement")
            continue
        sid = max(owned, key=lambda item: (bool(airfield(state_text[item])),
                                           item == capital, info["states"][item]["manpower"], -item))
        if not airfield(state_text[sid]):
            path = Path(info["states"][sid]["file"])
            state_encoding = "utf-8-sig" if path.read_bytes().startswith(b"\xef\xbb\xbf") else "utf-8"
            path.write_text(ensure_airfield(state_text[sid]), encoding=state_encoding, newline="\n")

        lore = info["tag2lore"].get(tag)
        count = 100 if lore in MAJOR_AIR else 50 if lore in REGIONAL_AIR else 25
        name = f"{tag} Basic Fighter"
        for suffix, equipment in (("legacy", "fighter_equipment_0"), ("bba", "small_plane_airframe_0")):
            variant = f' version_name = "{name}"' if suffix == "bba" else ""
            oob = (f'air_wings = {{\n\t{sid} = {{\n\t\t{equipment} = {{ owner = "{tag}" '
                   f'amount = {count}{variant} }}\n\t}}\n}}\n')
            (mod / f"history/units/{tag}_ktits_air_{suffix}.txt").write_text(oob, encoding="utf-8", newline="\n")
        addition = f"""{BEGIN}
if = {{
    limit = {{ has_dlc = "By Blood Alone" }}
    set_air_oob = "{tag}_ktits_air_bba"
    set_technology = {{ iw_small_airframe = 1 engines_1 = 1 aa_lmg = 1 }}
    create_equipment_variant = {{
        name = "{name}"
        type = small_plane_airframe_0
        modules = {{
            fixed_main_weapon_slot = light_mg_2x
            engine_type_slot = engine_1_1x
            special_type_slot_1 = empty
        }}
    }}
    else = {{
        set_air_oob = "{tag}_ktits_air_legacy"
        set_technology = {{ early_fighter = 1 }}
    }}
}}
{END}
"""
        updated, replacements = re.subn(rf"(?ms)^{BEGIN}\r?\n.*?^{END}\r?\n",
                                        lambda _: addition, history, count=1)
        if not replacements:
            history = re.sub(r'(?m)^\s*set_air_oob\s*=\s*"[^"\r\n]+"[^\r\n]*\r?\n', "\n", history)
            updated = history.rstrip() + "\n\n" + addition
        encoding = "utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf-8"
        country.write_text(updated, encoding=encoding, newline="\n")
        counts[tag] = count
    print(f"Starting air: {len(counts)} countries, {sum(counts.values())} aircraft per DLC setup")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mod", type=Path, default=Path(L.DEFAULT_MOD))
    build(parser.parse_args().mod)
