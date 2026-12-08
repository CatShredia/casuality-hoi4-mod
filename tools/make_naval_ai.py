"""Adapt wartime AI and 1.20 naval templates to Ktits starting fleets."""

import argparse
from collections import defaultdict
from pathlib import Path
import re

from PIL import Image

import lore_data as L


VANILLA = Path("D:/SteamLibrary/steamapps/common/Hearts of Iron IV")
PORT_FIELDS = re.compile(r"(\b(?:naval_base|location)\s*=\s*)(\d+)")
TASKFORCE_MINIMUMS = {"StrikeForce_1": 4, "PatrolReconForce_1": 1}
LANDING_TASKFORCE = "KtitsInvasionSupport"
WAR_AI_DEFINES = {
    "AGGRESSIVENESS_CHECK_BASE": 1.2,
    "AGGRESSIVENESS_CHECK_CAREFUL": 0.5,
    "MAX_DISTANCE_NAVAL_INVASION": 275,
    "MIN_INVASION_PLAN_VALUE_TO_EXECUTE": 0.22,
    # Keep the minimum port need. Lower the desired and maximum rear demand.
    "AREA_DEFENSE_CAPITAL_BASE_WEIGHT": "{ 0.5, 0.75, 1.0 }",
    "AREA_DEFENSE_HOME_BASE_WEIGHT": "{ 0.5, 0.7, 0.8 }",
    "AREA_DEFENSE_CAPITAL_COAST_WEIGHT": "{ 0.0, 0.1, 0.5 }",
    "AREA_DEFENSE_HOME_COAST_WEIGHT": "{ 0.0, 0.05, 0.35 }",
    "AREA_DEFENSE_MINCAP_MAX_CAPITAL_DEFENSE": 24,
    "AREA_DEFENSE_MINCAP_DESIRED_CAPITAL_DEFENSE": 3,
    "AREA_DEFENSE_MINCAP_MAX_HOME_AREA": 6,
    "AREA_DEFENSE_MINCAP_DESIRED_HOME_AREA": 2,
}
WARTIME_FRONTS = """# Give combat fronts priority over reserves on quiet borders.
ktits_wartime_front_priority = {
	enable = {
		is_ai = yes
		has_war = yes
	}
	abort_when_not_enabled = yes
	ai_strategy = {
		type = front_unit_request
		country_trigger = { has_war_with = FROM }
		value = 70
	}
	ai_strategy = {
		type = front_unit_request
		country_trigger = {
			is_neighbor_of = FROM
			NOT = { has_war_with = FROM }
			NOT = { has_wargoal_against = FROM }
		}
		value = -60
	}
}
"""
WARTIME_LANDINGS = """# Prefer amphibious plans if both sides have ports and there is a usable fleet.
ktits_wartime_landings = {
	enable = {
		is_ai = yes
		has_war = yes
		num_divisions > 3
		has_navy_size = { size > 5 }
		any_controlled_state = { naval_base > 0 }
		any_enemy_country = {
			any_controlled_state = { naval_base > 0 }
		}
	}
	abort_when_not_enabled = yes
	ai_strategy = { type = naval_invasion_focus value = 35 }
	ai_strategy = { type = naval_invasion_dominance_weight value = 65 }
	ai_strategy = {
		type = invasion_unit_request
		country_trigger = { has_war_with = FROM }
		value = 20
	}
}
"""
NAVAL_TECH_BEGIN = "# BEGIN KTITS STARTING NAVAL"
NAVAL_TECH_END = "# END KTITS STARTING NAVAL"
NAVAL_TECH_BLOCK = re.compile(r"(?m)^" + NAVAL_TECH_BEGIN + r"[^\n]*\n[\s\S]*?^" + NAVAL_TECH_END + r"[^\n]*\n\n?")
DESTROYER_TECHS = {
    "destroyer_1": ("NOT = { has_dlc = \"Man the Guns\" }", ("early_destroyer",)),
    "ship_hull_light_1": ('has_dlc = "Man the Guns"', ("early_ship_hull_light", "basic_battery")),
}


def read(path):
    return path.read_text(encoding="utf-8-sig")


def map_ports(mod, states):
    """Return port levels, owners, and actual neighboring sea region IDs."""
    map_dir = mod / "map"
    definitions = {}
    for line in (map_dir / "definition.csv").read_text(encoding="latin1").splitlines():
        row = line.split(";")
        if row[0].isdigit():
            definitions[int(row[0])] = (tuple(map(int, row[1:4])), row[4])
    land_colors = {color: pid for pid, (color, kind) in definitions.items() if kind == "land"}

    sea_regions = {}
    for path in (map_dir / "strategicregions").glob("*.txt"):
        text = read(path)
        region = int(re.search(r"\bid\s*=\s*(\d+)", text).group(1))
        provinces = re.search(r"\bprovinces\s*=\s*\{([^}]+)", text).group(1)
        for token in provinces.split():
            if not token.isdigit():
                continue
            province = int(token)
            if definitions[province][1] == "sea":
                sea_regions[province] = region

    port_regions = defaultdict(set)
    with Image.open(map_dir / "provinces.bmp") as bitmap:
        image = bitmap.convert("RGB")
        for line in read(map_dir / "buildings.txt").splitlines():
            row = line.split(";")
            if len(row) != 7 or row[1] != "naval_base_spawn":
                continue
            sid = int(row[0])
            region = sea_regions.get(int(row[6]))
            x, y = int(float(row[2])), image.height - 1 - int(float(row[4]))
            if region is None or sid not in states or not (0 <= x < image.width and 0 <= y < image.height):
                continue
            p = land_colors.get(image.getpixel((x, y)))
            if p in states[sid]["provs"]:
                port_regions[p].add(region)

    ports = defaultdict(dict)
    for sid, state in states.items():
        text = read(Path(state["file"]))
        for province, level in re.findall(r"(\d+)\s*=\s*\{[^{}]*?\bnaval_base\s*=\s*(\d+)", text):
            pid = int(province)
            if int(level) > 0 and pid in state["provs"] and pid in port_regions:
                ports[state["owner"]][pid] = (int(level), sid, port_regions[pid])
    return ports, port_regions


def adapt_taskforces(vanilla):
    path = vanilla / "common/ai_navy/taskforce/generic_taskforce_templates.txt"
    templates = read(path)
    for name, count in TASKFORCE_MINIMUMS.items():
        block = re.compile(rf"(?ms)(^{name}\s*=\s*\{{.*?^[ \t]*min_composition\s*=\s*\{{).*?(^[ \t]+\}}\s*^[ \t]*optimal_composition\b)")
        templates, matches = block.subn(
            rf"\g<1>\n\t\tdestroyer = {{ amount = {count} }}\n\g<2>", templates
        )
        if matches != 1:
            raise ValueError(f"{path}: unexpected {name} minimum composition")
    return templates + f"""
{LANDING_TASKFORCE} = {{
	ai_will_do = {{ factor = 1 }}
	mission = {{ naval_invasion_support }}
	min_composition = {{
		destroyer = {{ amount = 2 }}
	}}
	optimal_composition = {{
		destroyer = {{ amount = 4 }}
		light_cruiser = {{ amount = 1 }}
	}}
}}
"""


def adapt_fleets(vanilla):
    path = vanilla / "common/ai_navy/fleet/generic_fleet_templates.txt"
    fleets = read(path)
    optional = re.compile(r"(?ms)(^generic_dominance_fleet_1\s*=\s*\{.*?^[ \t]*optional_taskforces\s*=\s*\{)")
    fleets, matches = optional.subn(rf"\g<1>\n\t\t{LANDING_TASKFORCE} = 1", fleets)
    if matches != 1:
        raise ValueError(f"{path}: missing generic dominance fleet")
    return fleets


def adapt_goals(vanilla):
    path = vanilla / "common/ai_navy/goals/goals_generic.txt"
    goals = read(path)
    dominance = re.compile(
        r"(?ms)(^generic_naval_dominance\s*=\s*\{.*?^[ \t]*min_priority\s*=\s*)\d+"
        r"(\s*max_priority\s*=\s*)\d+"
    )
    # Keep part of the range below urgent home/invasion defense.
    goals, matches = dominance.subn(r"\g<1>8\g<2>21", goals)
    if matches != 1:
        raise ValueError(f"{path}: missing generic naval dominance priorities")
    return goals


def wartime_defines(vanilla):
    path = vanilla / "common/defines/00_defines.lua"
    vanilla_defines = read(path)
    missing = [key for key in WAR_AI_DEFINES
               if not re.search(rf"(?m)^[ \t]*{key}\s*=", vanilla_defines)]
    if missing:
        raise ValueError(f"{path}: missing wartime AI defines {missing}")
    return "".join(f"NDefines.NAI.{key} = {value}\n" for key, value in WAR_AI_DEFINES.items())


def write(mod, relative, text):
    path = mod / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def ensure_destroyer_technology(history, naval_types):
    """Keep the original named variants and supply any missing hull/module grants."""
    history = NAVAL_TECH_BLOCK.sub("", history)
    supplemental = []
    for equipment in sorted(naval_types & DESTROYER_TECHS.keys()):
        limit, technologies = DESTROYER_TECHS[equipment]
        missing = [tech for tech in technologies
                   if not re.search(rf"\b{tech}\s*=\s*(?:1|yes)\b", history)]
        if missing:
            grants = " ".join(f"{tech} = 1" for tech in missing)
            supplemental.append(f"if = {{\n\tlimit = {{ {limit} }}\n\tset_technology = {{ {grants} }}\n}}")
    if not supplemental:
        return history
    # Prefer the end of the vanilla tech copy when present. Its effects run first.
    anchor = (re.search(r"(?m)^# KTITS_TECH_END[^\n]*\n(?:[ \t]*\n)*", history)
              or re.search(r"(?m)^[ \t]*capital\s*=\s*\d+[^\n]*\n", history))
    offset = anchor.end() if anchor else 0
    block = "\n".join((NAVAL_TECH_BEGIN, *supplemental, NAVAL_TECH_END, "", ""))
    return history[:offset] + block + history[offset:]


def main(mod, vanilla):
    templates = adapt_taskforces(vanilla)
    fleets = adapt_fleets(vanilla)
    goals = adapt_goals(vanilla)
    defines = wartime_defines(vanilla)
    info = L.load_mod(mod)
    naval_ports, port_regions = map_ports(mod, info["states"])
    missions = defaultdict(set)
    changes = {}
    tech_changes = {}
    moves = set()
    unit_dir = mod / "history/units"
    for history in sorted((mod / "history/countries").glob("*.txt")):
        tag = history.name[:3]
        if tag not in info["tags"]:
            continue
        country = read(history)
        naval_types = set()
        for stem in sorted(set(re.findall(r'\bset_naval_oob\s*=\s*"([^"]+)"', country))):
            path = unit_dir / f"{stem}.txt"
            original = read(path)
            if not re.search(r"\bship\s*=\s*\{", original):
                continue
            naval_types.update(re.findall(r"\bequipment\s*=\s*\{\s*(\w+)\s*=\s*\{", original))
            ports = naval_ports[tag]
            if not ports:
                raise ValueError(f"{tag}: {path.name} has ships but the country has no usable port")

            def rebase(match):
                old = int(match.group(2))
                new = old
                if old not in ports:
                    old_regions = port_regions.get(old, set())
                    new = min(ports, key=lambda p: (not bool(ports[p][2] & old_regions), -ports[p][0], p))
                    moves.add((tag, old, new))
                return match.group(1) + str(new)

            updated = PORT_FIELDS.sub(rebase, original)
            if updated != original:
                changes[path] = updated
            homes = set(map(int, re.findall(r"\bnaval_base\s*=\s*(\d+)", updated)))
            if not homes:
                raise ValueError(f"{tag}: {path.name} has no naval base")
            for home in homes:
                _, state, regions = ports[home]
                for region in regions:
                    missions[tag, region].add(state)
        updated_country = ensure_destroyer_technology(country, naval_types)
        if updated_country != country:
            tech_changes[history] = updated_country

    strategies = [WARTIME_LANDINGS, WARTIME_FRONTS, "# Wartime home-water defense based on the mod map."]
    for (tag, region), states in sorted(missions.items()):
        home_states = "\n".join(f"\t\t\t{sid} = {{ is_owned_by = ROOT is_controlled_by = ROOT }}" for sid in sorted(states))
        strategies.append(f"""
ktits_coast_defense_{tag.lower()}_{region} = {{
	enable = {{
		original_tag = {tag}
		has_war = yes
		OR = {{
{home_states}
		}}
	}}
	abort_when_not_enabled = yes
	ai_strategy = {{ type = coast_defense id = {region} value = 60 }}
}}""")
    for path, text in changes.items():
        path.write_text(text, encoding="utf-8", newline="\n")
    for path, text in tech_changes.items():
        raw = path.read_bytes()
        newline = "\r\n" if b"\r\n" in raw else "\n"
        bom = b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b""
        path.write_bytes(bom + text.replace("\n", newline).encode("utf-8"))
    write(mod, "common/ai_navy/taskforce/generic_taskforce_templates.txt", templates)
    write(mod, "common/ai_navy/fleet/generic_fleet_templates.txt", fleets)
    write(mod, "common/ai_navy/goals/goals_generic.txt", goals)
    write(mod, "common/defines/zz_ktits_wartime_ai.lua", defines)
    write(mod, "common/ai_strategy/ktits_naval_ai.txt", "\n".join(strategies) + "\n")
    print(f"Naval AI: {len({tag for tag, _ in missions})} countries, {len(missions)} coastal priorities, moved bases {sorted(moves)}, supplemented naval technologies {[path.name[:3] for path in tech_changes]}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mod", type=Path, default=Path(L.DEFAULT_MOD))
    parser.add_argument("--vanilla", type=Path, default=VANILLA)
    args = parser.parse_args()
    main(args.mod, args.vanilla)
