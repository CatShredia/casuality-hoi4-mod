"""Rebalance starting industry, armed forces and strategic resources (1936).

Run after major forces and eastern fleet generation. Idempotent on repeated builds;
original land OOBs are stored beside the generated files with a non-game extension.
"""
import argparse
import json
import re
from collections import Counter
from pathlib import Path

import lore_data as L
from fix_vanilla_leftovers import cut, parse
from make_saraykum_balance import state_factories
from make_major_forces import history_addition, marked, navy_oob, patch
from make_eastern_fleet_balance import oob as fleet_oob

INDUSTRY = {"SOY": (100, 8, 12), "TMR": (45, 45, 5), "BRT": (65, 15, 30),
            "SVS": (60, 25, 2), "DMK": (40, 30, 4)}
ARMIES = {"SOY": 50, "TMR": 65, "BRT": 28, "SVS": 100, "DMK": 37}
FLEETS = {
    "BRT": {"destroyer": 70, "light_cruiser": 25, "battleship": 10, "submarine": 15},
    "SOY": {"destroyer": 40, "light_cruiser": 14, "battleship": 6, "submarine": 10},
    "TRV": {"destroyer": 26, "light_cruiser": 9, "battleship": 4, "submarine": 6},
    "SVS": {"destroyer": 9, "light_cruiser": 3, "battleship": 1, "submarine": 2},
    "TMR": {"destroyer": 12, "light_cruiser": 4, "battleship": 2, "submarine": 2},
    "DMK": {"destroyer": 9, "light_cruiser": 3, "battleship": 1, "submarine": 2},
    # Keep other large generated fleets below the four fleets named in the lore.
    "MUS": {"destroyer": 24, "light_cruiser": 8, "battleship": 3, "submarine": 5},
    "SVA": {"destroyer": 24, "light_cruiser": 8, "battleship": 3, "submarine": 5},
    "IRR": {"destroyer": 21, "light_cruiser": 7, "battleship": 3, "submarine": 4},
}
SLOTS = {"wasteland": 0, "enclave": 0, "tiny_island": 0, "small_island": 1,
         "pastoral": 1, "rural": 2, "large_island": 3, "town": 4,
         "large_town": 5, "city": 6, "large_city": 8, "metropolis": 10, "megalopolis": 12}
EXCLUDE = {"SOY": {685, 686}, "BRT": {480, 679, 684}}
KEYS = ("industrial_complex", "arms_factory", "dockyard")
MARKER = "# KTITS BALANCED LAND OOB"
LEGACY_BACKUP = L.REPO / "no_commit" / "temp" / "balance_oob"
RESOURCES = {
    315: {"oil": 45}, 292: {"oil": 30, "tungsten": 18, "aluminium": 0, "chromium": 0},
    284: {"oil": 18}, 235: {"rubber": 28}, 174: {"rubber": 20},
    119: {"aluminium": 20, "tungsten": 0, "chromium": 0},
    120: {"chromium": 20}, 35: {"tungsten": 18}, 95: {"chromium": 15}, 188: {"aluminium": 12},
}
EXPECTED_OWNERS = {315: "X10", 292: "TAD", 284: "DOS", 235: "AJA", 174: "MLN",
                   119: "TAD", 120: "TAD", 35: "FIU", 95: "FIU", 188: "FIU"}


def direct_scalars(body):
    chars = list(body)
    for _, start, _, end, _, depth in parse(body):
        if depth == 0:
            chars[start:end] = " " * (end - start)
    return "".join(chars)


def allocate(states, target, lore):
    caps, ports = {}, set()
    for sid, state in states.items():
        t = Path(state["file"]).read_text(encoding="utf-8-sig")
        category = re.search(r"\bstate_category\s*=\s*(\w+)", t)
        if not category or category[1] not in SLOTS:
            raise ValueError(f"Unknown state category in {sid}")
        caps[sid] = min(25, SLOTS[category[1]] + (2 if lore == "BRT" else 0))
        if re.search(r"\bnaval_base\s*=\s*[1-9]\d*", t):
            ports.add(sid)
    result = {sid: Counter() for sid in states}
    for key, amount in (("dockyard", target[2]), ("arms_factory", target[1]), ("industrial_complex", target[0])):
        for _ in range(amount):
            choices = [sid for sid in states if sum(result[sid].values()) < caps[sid]
                       and result[sid][key] < 10 and (key != "dockyard" or sid in ports)]
            if not choices:
                raise ValueError(f"Not enough valid slots for {lore} {key}")
            sid = min(choices, key=lambda x: (result[x][key], sum(result[x].values()) / max(caps[x], 1), -caps[x], x))
            result[sid][key] += 1
    return result


def set_industry(text, values, extra):
    text = re.sub(r"(?m)^[ \t]*add_extra_state_shared_building_slots\s*=\s*2\s*# KTITS_BALANCE_SLOTS[ \t]*\n", "", text)
    node = state_factories(text)
    if node is None:
        if any(values.values()):
            raise ValueError("Missing history buildings block")
        return text
    _, _, opening, end, _, _ = node
    body = text[opening + 1:end - 1]
    direct = direct_scalars(body)
    spans = [(m.start(), m.end()) for m in re.finditer(r"(?m)^[ \t]*(?:industrial_complex|arms_factory|dockyard)\s*=\s*\d+[ \t]*(?:#[^\n]*)?\n?", direct)]
    for start, finish in reversed(spans):
        body = body[:start] + body[finish:]
    lines = "".join(f"\t\t\t{k} = {values[k]}\n" for k in KEYS if values[k])
    text = text[:opening + 1] + "\n" + lines + body.lstrip("\n") + text[end - 1:]
    if extra:
        history = next(n for n in parse(text) if n[0] == "history" and n[5] == 1)
        text = text[:history[2] + 1] + "\n\t\tadd_extra_state_shared_building_slots = 2 # KTITS_BALANCE_SLOTS" + text[history[2] + 1:]
    return text


def rebalance_resources(text, sid, owner):
    node = next((n for n in parse(text) if n[0] == "resources" and n[5] == 1), None)
    if node is None:
        if sid in RESOURCES:
            raise ValueError(f"Missing resources block in state {sid}")
        return text
    _, _, opening, end, _, _ = node
    body = text[opening + 1:end - 1]
    changes = dict(RESOURCES.get(sid, {}))
    for key, value in re.findall(r"\b(oil|rubber|steel|aluminium|tungsten|chromium)\s*=\s*(\d+)", body):
        value = int(value)
        if key == "rubber": changes.setdefault(key, min(value, 8))
        if owner == "MAK" and key == "oil": changes.setdefault(key, min(value, 12))
        if owner == "MAK" and key == "steel": changes.setdefault(key, min(value, 25))
        if owner in {"MAK", "TAD", "GHI", "AME", "FIU"} and key in {"aluminium", "tungsten", "chromium"}:
            main = ("aluminium", "tungsten", "chromium")[sid % 3]
            changes.setdefault(key, min(value, 20) if key == main else 0)
    for key, value in changes.items():
        pattern = rf"\b{key}\s*=\s*\d+"
        if re.search(pattern, body): body = re.sub(pattern, f"{key} = {value}", body, count=1)
        else: body += f"\n\t\t{key} = {value}"
    return text[:opening + 1] + body + text[end - 1:]


def land(text, path, target):
    backup = path.with_name(path.name + ".ktits-original")
    if MARKER not in text:
        backup.write_text(text, encoding="utf-8", newline="\n")
    elif not backup.is_file():
        legacy = LEGACY_BACKUP / path.name
        if not legacy.is_file():
            raise ValueError(f"Missing original OOB backup {backup}; re-export the map")
        backup.write_text(legacy.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    original = backup.read_text(encoding="utf-8")
    nodes = [(start, end) for key, start, _, end, parent, _ in parse(original)
             if key == "division" and parent == "units"]
    if len(nodes) < target:
        if not nodes:
            raise ValueError(f"{path.name}: no starting divisions to extend")
        additions = []
        for i in range(target - len(nodes)):
            start, end = nodes[i % len(nodes)]
            division = original[start:end]
            division, changed = re.subn(r'\bname\s*=\s*"[^\"]*"', f'name = "Ktits Reserve {i + 1}"', division, count=1)
            if not changed:
                raise ValueError(f"{path.name}: unnamed division")
            additions.append("\n\t" + division + "\n")
        units = next(n for n in parse(original) if n[0] == "units" and n[5] == 0)
        return MARKER + "\n" + original[:units[3] - 1] + "".join(additions) + original[units[3] - 1:]
    keep = {round(i * (len(nodes) - 1) / (target - 1)) for i in range(target)}
    # Keep the first three specialized formations from make_major_forces.
    for i in range(min(3, target)):
        if i not in keep:
            keep.remove(max(keep - {0, 1, 2})); keep.add(i)
    return MARKER + "\n" + cut(original, [span for i, span in enumerate(nodes) if i not in keep])


def build(mod):
    info = L.load_mod(mod)
    tags = {lore: tag for tag, lore in info["tag2lore"].items()}
    for sid, owner in EXPECTED_OWNERS.items():
        if info["states"].get(sid, {}).get("owner") != owner:
            raise ValueError(f"Resource state {sid} is no longer owned by {owner}")
    for lore, target in INDUSTRY.items():
        tag = tags[lore]
        states = {sid: s for sid, s in info["states"].items()
                  if s["owner"] == tag and sid not in EXCLUDE.get(lore, set())}
        plan = allocate(states, target, lore)
        for sid, state in states.items():
            patch(Path(state["file"]), lambda text, sid=sid: set_industry(text, plan[sid], lore == "BRT"))
        for sid in EXCLUDE.get(lore, set()):
            state = info["states"].get(sid)
            if state and state["owner"] == tag:
                patch(Path(state["file"]), lambda text: set_industry(text, Counter(), False))
    for sid, state in info["states"].items():
        patch(Path(state["file"]), lambda text, sid=sid, owner=state["owner"]: rebalance_resources(text, sid, owner))
    for lore, count in ARMIES.items():
        tag = tags[lore]
        history, = (mod / "history/countries").glob(f"{tag} - *.txt")
        text = history.read_text(encoding="utf-8-sig")
        for stem in set(re.findall(r'\b(?:set_oob|oob)\s*=\s*"([^\"]+)"', text)):
            path = mod / "history/units" / (stem + ".txt")
            patch(path, lambda content, path=path: land(content, path, count))
    for lore, plan in FLEETS.items():
        tag = tags[lore]
        history, = (mod / "history/countries").glob(f"{tag} - *.txt")
        if lore in {"TRV", "DMK", "MUS", "SVA", "IRR"}:
            patch(history, lambda text: marked(text, history_addition(tag, True)))
        for stem in set(re.findall(r'\bset_naval_oob\s*=\s*"([^\"]+)"', history.read_text(encoding="utf-8-sig"))):
            path = mod / "history/units" / (stem + ".txt")
            designer = stem.endswith("_mtg")
            text = path.read_text(encoding="utf-8-sig")
            port = int(re.search(r"\bnaval_base\s*=\s*(\d+)", text)[1])
            mixed = navy_oob(text, tag, designer)
            patch(path, lambda _: fleet_oob(mixed, tag, designer, plan, port))
    print("Major-power balance:", json.dumps({"industry": INDUSTRY, "armies": ARMIES, "fleets": FLEETS}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mod", type=Path, default=Path(L.DEFAULT_MOD))
    build(parser.parse_args().mod)
