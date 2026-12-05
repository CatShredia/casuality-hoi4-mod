"""Cut three fixed coastal provinces out of the known RandomParadox Musi map."""

import argparse
import re
from pathlib import Path

import numpy as np
from PIL import Image

import lore_data as L
from musi_enclave_data import CUTS


def require(condition, message):
    if not condition:
        raise ValueError(f"Musi map: {message}")


def pixel(row, height):
    return int(float(row[2])), height - 1 - int(float(row[4]))


def ensure_port(entries, image, land, sid, sea_ids):
    height = image.shape[0]
    spawns = [entry for entry in entries if entry[1] == "naval_base_spawn"]
    if any(entry[0] == str(sid) and pixel(entry, height) in land for entry in spawns):
        return False
    shore = []
    for x, y in sorted(land):
        for nx, ny in ((x+1, y), (x-1, y), (x, y+1), (x, y-1)):
            sea_id = sea_ids.get(tuple(image[ny, nx]))
            if sea_id is not None:
                shore.append((x, y, sea_id))
    require(shore, f"state {sid} has no placement for a port")
    center_x = sum(x for x, _ in land) / len(land)
    center_y = sum(y for _, y in land) / len(land)
    x, y, sea_id = min(shore, key=lambda p: ((p[0] - center_x)**2 + (p[1] - center_y)**2, p))
    nearby = min(spawns, key=lambda entry: (pixel(entry, height)[0] - x)**2 +
                                           (pixel(entry, height)[1] - y)**2)
    entries.append([str(sid), "naval_base_spawn", str(x), nearby[3], str(height-1-y), nearby[5], str(sea_id)])
    return True


def ensure_state_sites(entries, land, sid, height):
    sites = ("air_base", "rocket_site_spawn")
    existing = {entry[1] for entry in entries if entry[0] == str(sid)}
    if all(site in existing for site in sites):
        return False
    center_x = sum(x for x, _ in land) / len(land)
    center_y = sum(y for _, y in land) / len(land)
    x, y = min(land, key=lambda p: ((p[0] - center_x)**2 + (p[1] - center_y)**2, p))
    for site in sites:
        if site not in existing:
            nearby = min((entry for entry in entries if entry[1] == site),
                         key=lambda entry: (pixel(entry, height)[0] - x)**2 +
                                           (pixel(entry, height)[1] - y)**2)
            entries.append([str(sid), site, str(x), nearby[3], str(height-1-y), nearby[5], "0"])
    return True


def main(mod):
    map_dir = mod / "map"
    states_dir = mod / "history/states"
    definition = map_dir / "definition.csv"
    bitmap = map_dir / "provinces.bmp"
    definition_text = definition.read_text(encoding="latin1")
    rows = {int(row[0]): row for line in definition_text.splitlines()
            if (row := line.split(";"))[0].isdigit()}
    image = np.array(Image.open(bitmap).convert("RGB"))
    require(image.shape == (2816, 4608, 3), "unexpected bitmap dimensions")
    existing = [new_pid in rows or (states_dir / f"{new_sid}.txt").exists()
                for _, _, _, new_sid, new_pid, *_ in CUTS]
    require(all(existing) or not any(existing), "incomplete previous split or occupied IDs")
    built = all(existing)
    colors = {tuple(map(int, row[1:4])) for row in rows.values()}
    sea_ids = {tuple(map(int, row[1:4])): int(row[0]) for row in rows.values() if row[4] == "sea"}
    region_blocks = {}
    for path in (map_dir / "strategicregions").glob("*.txt"):
        source = path.read_text(encoding="utf-8-sig")
        match = re.search(r"\bprovinces\s*=\s*\{([^}]+)\}", source)
        if match:
            region_blocks[path] = (source, match, set(map(int, match[1].split())))
    rows_by_file = {}
    for name in ("unitstacks.txt", "buildings.txt"):
        path = map_dir / name
        rows_by_file[path] = [line.split(";") for line in path.read_text().splitlines()]
    writes = {}
    buildings_path = map_dir / "buildings.txt"
    buildings = rows_by_file[buildings_path]
    buildings_changed = False
    new_definitions = []
    for sid, pid, area, new_sid, new_pid, _, color, first_row, spans in CUTS:
        row = rows[pid]
        old_color = tuple(map(int, row[1:4]))
        require(row[4:6] == ["land", "true"], f"province {pid} is no longer coastal land")
        cut = {(x, y) for y, (left, right) in enumerate(spans, first_row)
               for x in range(left, right + 1)}
        xs, ys = zip(*cut)
        expected_color = color if built else old_color
        require(np.all(image[ys, xs] == expected_color), f"selected area in province {pid} changed")
        left, right = min(xs) - 48, max(xs) + 49
        top, bottom = min(ys) - 48, max(ys) + 49
        local = image[top:bottom, left:right]
        remaining_y, remaining_x = np.where(np.all(local == old_color, axis=2))
        require(len(remaining_x) == area - (len(cut) if built else 0), f"area of province {pid} changed")
        rest = {(int(x + left), int(y + top)) for x, y in zip(remaining_x, remaining_y)} - cut
        matches = [(p, data) for p, data in region_blocks.items() if pid in data[2]]
        require(len(matches) == 1, f"province {pid} must be in exactly one strategic region")
        region_path, (region, match, region_ids) = matches[0]
        if built:
            new_state = states_dir / f"{new_sid}.txt"
            require(new_pid in rows and tuple(map(int, rows[new_pid][1:4])) == color
                    and new_pid in region_ids and new_state.is_file()
                    and re.search(rf"\bprovinces\s*=\s*\{{\s*{new_pid}\s*\}}",
                                  new_state.read_text(encoding="utf-8-sig")),
                    f"previous split {new_sid}/{new_pid} does not match the map")
            buildings_changed |= ensure_port(buildings, image, rest, sid, sea_ids)
            buildings_changed |= ensure_port(buildings, image, cut, new_sid, sea_ids)
            buildings_changed |= ensure_state_sites(buildings, rest, sid, image.shape[0])
            buildings_changed |= ensure_state_sites(buildings, cut, new_sid, image.shape[0])
            continue
        require(color not in colors, f"color {color} already exists")
        state_path = states_dir / f"{sid}.txt"
        state = state_path.read_text(encoding="utf-8-sig")
        require(re.search(r"\bowner\s*=\s*AJA\b", state), f"state {sid} has an unexpected owner")
        state_provs = re.search(r"\bprovinces\s*=\s*\{([^}]+)\}", state)
        require(state_provs and pid in map(int, state_provs[1].split()), f"province {pid} left state {sid}")
        state_area = sum(int(np.count_nonzero(np.all(image == tuple(map(int, rows[p][1:4])), axis=2)))
                         for p in map(int, state_provs[1].split()))

        def share(value):
            return (int(value) * len(cut) + state_area // 2) // state_area

        manpower = re.search(r"(\bmanpower\s*=\s*)(\d+)", state)
        resources = re.search(r"(\bresources\s*=\s*\{)([^}]+)", state)
        require(manpower and resources, f"state {sid} lacks manpower or resources")
        moved_resources = []

        def adjust_resource(match):
            moved = share(match[3])
            if moved:
                moved_resources.append(f"{match[1]} = {moved}")
            return f"{match[1]}{match[2]}{int(match[3]) - moved}"

        resource_text = re.sub(r"(\w+)(\s*=\s*)(\d+)", adjust_resource, resources[2])
        state = state[:resources.start(2)] + resource_text + state[resources.end(2):]
        new_manpower = share(manpower[2])
        state = re.sub(r"(\bmanpower\s*=\s*)\d+", rf"\g<1>{int(manpower[2])-new_manpower}", state)
        writes[state_path] = state
        writes[states_dir / f"{new_sid}.txt"] = (
            f'state = {{\n\tid = {new_sid}\n\tname = "STATE_{new_sid}"\n'
            f'\tmanpower = {new_manpower}\n\tstate_category = enclave\n'
            f'\tresources = {{ {" ".join(moved_resources)} }}\n'
            '\thistory = {\n\t\towner = AJA\n\t\tadd_core_of = AJA\n\t}\n'
            f'\tprovinces = {{ {new_pid} }}\n}}\n'
        )
        new_definitions.append(";".join([str(new_pid), *map(str, color), *row[4:]]))
        writes[region_path] = region[:match.end(1)] + f" {new_pid} " + region[match.end(1):]

        height = image.shape[0]
        stack_path = map_dir / "unitstacks.txt"
        stacks = rows_by_file[stack_path]
        stack_rows = [entry for entry in stacks if entry[0] == str(pid)]
        require(any(entry[1] == "0" for entry in stack_rows), f"province {pid} lacks a unit position")
        center = (sum(xs) / len(cut), sum(ys) / len(cut))
        new_x, new_y = min(cut, key=lambda p: ((p[0] - center[0])**2 + (p[1] - center[1])**2, p))
        for entry in stack_rows:
            x, y = pixel(entry, height)
            if entry[1] in ("0", "1"):
                new_entry = entry.copy()
                new_entry[0] = str(new_pid)
                new_entry[2], new_entry[4] = str(new_x), str(height - 1 - new_y)
                stacks.append(new_entry)
            if (x, y) in cut:
                rest_x, rest_y = min(rest, key=lambda p: ((p[0] - x)**2 + (p[1] - y)**2, p))
                entry[2], entry[4] = str(rest_x), str(height - 1 - rest_y)
        for entry in buildings:
            if entry[0] == str(sid) and pixel(entry, height) in cut:
                entry[0] = str(new_sid)
        image[ys, xs] = color
        ensure_port(buildings, image, rest, sid, sea_ids)
        ensure_port(buildings, image, cut, new_sid, sea_ids)
        ensure_state_sites(buildings, rest, sid, height)
        ensure_state_sites(buildings, cut, new_sid, height)

    if built:
        if buildings_changed:
            buildings_path.write_text("\n".join(";".join(entry) for entry in buildings), encoding="utf-8")
        print("Musi: three coastal cuts already present")
        return
    require(list(range(max(rows) + 1, max(rows) + 4)) == [cut[4] for cut in CUTS],
            "new province IDs would not be contiguous")
    for path, entries in rows_by_file.items():
        writes[path] = "\n".join(";".join(entry) for entry in entries)
    for path, contents in writes.items():
        path.write_text(contents, encoding="utf-8")
    definition.write_text(definition_text.rstrip() + "\n" + "\n".join(new_definitions) + "\n", encoding="latin1")
    Image.fromarray(image).save(bitmap)
    print("Musi: created three coastal provinces and states")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mod", type=Path, default=Path(L.DEFAULT_MOD))
    main(parser.parse_args().mod)
