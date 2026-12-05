"""Reduce railways in southern Kytai, Magnolia and the Khangar Ulus.

The two retained lines are the documented transit links from the Soviet Union to
Kytai: one through TIW and one through X10.  The script runs after Kazualia's
railway pass and is idempotent on the generated map.
"""
import argparse
from pathlib import Path

import kytai_irakut_data as KID
import lore_data as L

parser = argparse.ArgumentParser()
parser.add_argument("--mod", default=L.DEFAULT_MOD)
mod = Path(parser.parse_args().mod)
info = L.load_mod(mod)
province_owner = {p: state["owner"] for state in info["states"].values() for p in state["provs"]}
south_tags = {"X03", "X04", "X05", "X06", "X07", "X08", "X09"}
south_provinces = {p for p, owner in province_owner.items() if owner in south_tags}
tiw_provinces = {p for p, owner in province_owner.items() if owner == "TIW"}
x10_provinces = {p for p, owner in province_owner.items() if owner == "X10"}

# Stable signatures from the exported map: each path touches its country, MAK
# and a Kytai country.  They identify the intended two Soviet–Kytai corridors.
keep_signature = {"TIW": (857, 862, 1932), "X10": (857, 868, 4217)}
rows = []
for line in (mod / "map/railways.txt").read_text(encoding="utf-8").splitlines():
    parts = line.split()
    assert len(parts) >= 2 and int(parts[1]) == len(parts) - 2, line
    provinces = [int(p) for p in parts[2:]]
    rows.append((parts[0], provinces))

keepers = {}
for country, signature in keep_signature.items():
    # RandomParadox has a reverse duplicate for each corridor.  Keep the
    # canonical orientation, identified by its first two province IDs.
    matches = [(level, provinces) for level, provinces in rows
               if provinces[:2] == list(signature[:2]) and signature[2] in provinces]
    assert len(matches) == 1, (country, len(matches), matches)
    keepers[country] = matches[0]

out, removed = [], 0
for level, provinces in rows:
    keep = any((level, provinces) == row for row in keepers.values())
    hits_reduced_area = set(provinces) & (south_provinces | tiw_provinces | x10_provinces)
    if hits_reduced_area and not keep:
        removed += 1
        continue
    out.append(f"{level} {len(provinces)} " + " ".join(map(str, provinces)) + " ")
(mod / "map/railways.txt").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
print(f"Kytai railways: removed {removed}; retained TIW and X10 Soviet–Kytai corridors")
