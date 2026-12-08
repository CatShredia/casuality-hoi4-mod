"""Reduce Saraykum's starting army, industry and railway network."""
import argparse
from itertools import groupby, pairwise
from pathlib import Path
import re

from fix_vanilla_leftovers import cut, parse
import lore_data as L
from make_major_forces import patch


DIVISION_LIMITS = {"Militia Division": 4, "Infantry Division": 2, "Cavalry Division": 2}
FACTORIES = {
    119: {"industrial_complex": 2, "arms_factory": 1},
    292: {"industrial_complex": 3, "arms_factory": 2},
}
RAILWAYS = (
    (3093, 3127, 3096, 3124, 3112, 3107, 3118, 3094),
    (3093, 3127, 561, 1289),
    (1289, 1311, 1312, 1308, 1291, 1320, 1321, 1325),
)
FACTORY_LINE = re.compile(r"(?m)^([ \t]*(industrial_complex|arms_factory)[ \t]*=[ \t]*)(\d+)")


def land_oob_paths(mod, tag):
    history, = (mod / "history/countries").glob(f"{tag} - *.txt")
    names = re.findall(r'(?m)^\s*(?:oob|set_oob)\s*=\s*"([^"]+)"', history.read_text(encoding="utf-8-sig"))
    assert names, f"{tag}: no starting land OOB"
    return [mod / "history/units" / (name + ".txt") for name in dict.fromkeys(names)]


def land_divisions(text):
    for key, start, opening, end, parent, _ in parse(text):
        if key == "division" and parent == "units":
            body = text[opening:end]
            location = int(re.search(r"\blocation\s*=\s*(\d+)", body).group(1))
            template = re.search(r'\bdivision_template\s*=\s*"([^"]+)"', body).group(1)
            yield (start, end), location, template


def reduce_divisions(text, province_state, capital):
    divisions = list(land_divisions(text))
    deployed = {capital}
    keep = set()
    for template, count in DIVISION_LIMITS.items():
        candidates = [d for d in divisions if d[2] == template and d[1] in province_state]
        assert len(candidates) >= count, (template, len(candidates), count)
        for n in range(count):
            # Keep one militia division in the capital and spread other units out.
            if template == "Militia Division" and n == 0:
                preferred = next((d for d in candidates if province_state[d[1]] == capital), candidates[0])
            else:
                preferred = next((d for d in candidates if province_state[d[1]] not in deployed), candidates[0])
            candidates.remove(preferred)
            keep.add(preferred[0])
            deployed.add(province_state[preferred[1]])
    return cut(text, [span for span, _, _ in divisions if span not in keep])


def state_factories(text):
    return next((node for node in parse(text) if node[0] == "buildings" and node[4] == "history" and node[5] == 2), None)


def reduce_factories(text, limits):
    buildings = state_factories(text)
    if buildings is None:
        assert not limits, "Saraykum industrial state lacks a starting buildings block"
        return text
    _, _, opening, end, _, _ = buildings
    body = text[opening:end]
    assert limits.keys() <= {match[2] for match in FACTORY_LINE.finditer(body)}, body
    body = FACTORY_LINE.sub(lambda m: m[1] + str(limits.get(m[2], 0)), body)
    return text[:opening] + body + text[end:]


def railway_row(level, provinces):
    return f"{level} {len(provinces)} " + " ".join(map(str, provinces))


def reduce_railways(text, owned):
    out = []
    existing_edges = set()
    for row in text.splitlines():
        if not row.strip():
            out.append(row)
            continue
        level, count, *provinces = map(int, row.split())
        assert count == len(provinces), row
        if owned.isdisjoint(provinces):
            out.append(row)
            continue
        existing_edges.update(tuple(sorted(edge)) for edge in pairwise(provinces))
        for inside, run in groupby(provinces, key=owned.__contains__):
            outside = list(run)
            if not inside and len(outside) >= 2:
                out.append(railway_row(level, outside))
    for provinces in RAILWAYS:
        assert owned.issuperset(provinces), ("Saraykum railway crosses a border", provinces)
        assert all(tuple(sorted(edge)) in existing_edges for edge in pairwise(provinces)), (
            "Saraykum railway missing from source map", provinces
        )
        out.append(railway_row(1, provinces))
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mod", default=L.DEFAULT_MOD)
    mod = Path(parser.parse_args().mod)
    info = L.load_mod(mod)
    tag, = (tag for tag, lore in info["tag2lore"].items() if lore == "SRK")
    states = {sid: s for sid, s in info["states"].items() if s["owner"] == tag}
    assert FACTORIES.keys() <= states.keys(), "Saraykum industrial states changed"
    province_state = {p: sid for sid, state in states.items() for p in state["provs"]}
    capital = info["capital_state"]["SRK"]

    for path in land_oob_paths(mod, tag):
        patch(path, lambda text: reduce_divisions(text, province_state, capital))
    for sid, state in states.items():
        patch(Path(state["file"]), lambda text: reduce_factories(text, FACTORIES.get(sid, {})))
    patch(mod / "map/railways.txt", lambda text: reduce_railways(text, set(province_state)))
    print(f"Saraykum ({tag}): 8 divisions, 5 civilian factories, 3 military factories, 3 railway lines")


if __name__ == "__main__":
    main()
