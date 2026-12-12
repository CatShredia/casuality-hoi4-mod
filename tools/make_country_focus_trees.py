"""Publish the composed generic focuses once and select their roots per tree."""

import argparse
import re
from pathlib import Path

from fix_vanilla_leftovers import parse
from brittan_focus_layout import CONTINUOUS_Y as BRITTAN_CONTINUOUS_Y
import lore_data as L


SHARED_FILE = "ktits_shared_country_focuses.txt"
BASE_ROOTS = ("ktits_cas_culture", "ktits_cas_rest", "ktits_pol_root", "ktits_edu_root", "ktits_eco_root")
KYT_ROOTS = ("ktits_kytai_defence_intrusion", "ktits_kytai_economy_survey",
             "ktits_kytai_land", "ktits_kytai_external_border")
COUNTRY_ROOTS = {
    "afr": ("ktits_kytai_afr_staff",),
    "x06": ("ktits_kytai_x06_opposition",),
    "brt": ("ktits_regional_brt_course",),
    "dmk": ("ktits_dmk_register", "ktits_dmk_markets", "ktits_dmk_review", "ktits_regional_dmk_east"),
    "csk": ("ktits_csk_circle", "ktits_csk_inventory", "ktits_csk_guards"),
    "clb": ("ktits_clb_government", "ktits_clb_industry", "ktits_clb_railways", "ktits_clb_apparatus"),
    "trv": ("ktits_regional_trv_council",),
    "soy": ("ktits_soy_session", "ktits_soy_industry", "ktits_soy_navy", "ktits_soy_army"),
    "tmr": ("ktits_tmr_edict", "ktits_tmr_industry", "ktits_tmr_forces", "ktits_tmr_foreign"),
    "fdp": ("ktits_fdp_session", "ktits_fdp_public_works", "ktits_fdp_defense", "ktits_fdp_compacts"),
}
LOCAL_POLITICS_SHARED_ROOTS = tuple(root for root in BASE_ROOTS if root != "ktits_pol_root")
LOCAL_POLITICS_CONTINUOUS_Y = 2500
LOCAL_POLITICS_TAGS = {"dmk": "DMK", "csk": "KZZ", "clb": "CLB", "trv": "TRV"}
NATIONAL_ONLY_TAGS = {"soy": "SOY", "tmr": "TMR", "fdp": "FDP"}
REGIONAL_ROOT = "ktits_irakut_declare_unification"


def original_focus_view(tree, directory):
    """Reconstruct the composed focus definitions for checks that inspect their effects."""
    shared = directory / SHARED_FILE
    if "shared_focus = ktits_cas_culture" not in tree or not shared.is_file():
        return tree
    body = shared.read_text(encoding="utf-8-sig")
    body = re.sub(r"(?m)^(\s*)shared_focus(?=\s*=\s*\{)", r"\1focus", body)
    insertion = tree.index("\tshared_focus =")
    return tree[:insertion] + body + tree[tree.rindex("}"):]


def root_refs(roots):
    return "".join(f"\tshared_focus = {root}\n" for root in roots)


def build(mod):
    folder = mod / "common/national_focus"
    generic_path = folder / "generic.txt"
    current = generic_path.read_text(encoding="utf-8-sig")
    source = original_focus_view(current, folder)
    definitions = [(start, end) for key, start, _, end, _, depth in parse(source)
                   if key == "focus" and depth == 1]
    if not definitions:
        raise ValueError("No focus definitions in the composed generic tree")

    roots = []
    for start, end in definitions:
        body = source[start:end]
        if not re.search(r"(?m)^\s*prerequisite\s*=", body):
            roots.append(re.search(r"(?m)^\s*id\s*=\s*(\w+)", body)[1])
    special = {root for group in COUNTRY_ROOTS.values() for root in group}
    expected = {*BASE_ROOTS, *KYT_ROOTS, REGIONAL_ROOT, *special}
    if missing := expected - set(roots):
        raise ValueError(f"Missing roots in composed generic tree: {sorted(missing)}")

    first = source.rfind("\n", 0, definitions[0][0]) + 1
    # Keep branch markers with their definitions so the existing content checks can inspect them.
    initial_marker = source.rfind("# KTITS_CASUALITY_BRANCH_BEGIN", 0, first)
    start = initial_marker if initial_marker >= 0 else first
    close = source.rindex("}")
    body = source[start:close]
    shared = re.sub(r"(?m)^(\s*)focus(?=\s*=\s*\{)", r"\1shared_focus", body)
    (folder / SHARED_FILE).write_text(shared, encoding="utf-8", newline="\n")
    generic = source[:start] + root_refs(root for root in roots if root not in special) + source[close:]
    generic_path.write_text(generic, encoding="utf-8", newline="\n")

    lore_tags = {lore: tag for tag, lore in L.load_mod(mod)["tag2lore"].items()}
    tree_tags = {"afr": "AFR", "x06": "X06", "brt": lore_tags["BRT"]}
    tree_tags.update({name: lore_tags[lore] for name, lore in LOCAL_POLITICS_TAGS.items()})
    tree_tags.update({name: lore_tags[lore] for name, lore in NATIONAL_ONLY_TAGS.items()})
    for name, tag in tree_tags.items():
        local_roots = COUNTRY_ROOTS[name]
        if name == "brt":
            selected = local_roots
            continuous_y = BRITTAN_CONTINUOUS_Y
        elif name in LOCAL_POLITICS_TAGS:
            selected = (*LOCAL_POLITICS_SHARED_ROOTS, *local_roots)
            continuous_y = LOCAL_POLITICS_CONTINUOUS_Y
        elif name in NATIONAL_ONLY_TAGS:
            selected = local_roots
            continuous_y = LOCAL_POLITICS_CONTINUOUS_Y
        else:
            selected = (*BASE_ROOTS, *KYT_ROOTS, *local_roots, REGIONAL_ROOT)
            continuous_y = 1450
        filters = ("search_filter_prios = {\n" + "".join(
            f"    FOCUS_FILTER_KTITS_TMR_{key} = {950 - i}\n"
            for i, key in enumerate(("WORLD", "REPUBLIC", "IMPERIUM", "EQUAL", "FOREIGN"))) + "}\n\n") if name == "tmr" else ""
        tree = filters + f"""focus_tree = {{
    id = ktits_{name}_focus
    country = {{
        factor = 0
        modifier = {{ add = 1000 original_tag = {tag} }}
    }}
    default = no
    reset_on_civilwar = no
    continuous_focus_position = {{ x = 40 y = {continuous_y} }}
    initial_show_position = {{ focus = {local_roots[0]} }}
{root_refs(selected)}}}
"""
        (folder / f"ktits_{name}_tree.txt").write_text(tree, encoding="utf-8", newline="\n")
    print(f"Country focus trees: {len(definitions)} shared definitions; separate trees: {', '.join(tree_tags.values())}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mod", type=Path, default=Path(L.DEFAULT_MOD))
    parser.add_argument("--restore", action="store_true")
    args = parser.parse_args()
    if args.restore:
        generic = args.mod / "common/national_focus/generic.txt"
        original = generic.read_text(encoding="utf-8-sig")
        restored = original_focus_view(original, generic.parent)
        if restored != original:
            generic.write_text(restored, encoding="utf-8", newline="\n")
    else:
        build(args.mod)
