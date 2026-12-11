"""Run every post-export step on the freshly exported mod, check it, and zip it. Run this after each RandomParadox export.

Order includes startmap_restore before iberia/population and startmap after rulers, before casuality, education and splits; all other steps follow the list below, with debug late and check last.
Each step is its own script and can still be run alone. The steps are idempotent, so running the whole chain twice is safe.

Rivers: RandomParadox's own rivers.bmp is saved as no_commit/temp/rivers.bmp.orig whenever the mod's file is not the one this chain built
(compared by sha256 with no_commit/temp/rivers_built.sha), so a new export is detected automatically.

Usage: python tools/post_export.py [--names-mode style|lore] [--max-idx N] [--no-zip] [--skip a,b] [--mod PATH]
  --names-mode  how states/cities without lore names are named (default: style = generated names in the country's style; lore = "<country> N")
  --max-idx     widest river palette index (default 3: width by index is not confirmed in the game yet)
  --skip        comma separated steps to skip; startmap_restore and startmap must normally run together, and check must run last
"""
import argparse, hashlib, shutil, subprocess, sys, time
from pathlib import Path
import lore_data as L

ap = argparse.ArgumentParser()
ap.add_argument("--mod", default=L.DEFAULT_MOD)
ap.add_argument("--names-mode", choices=["style", "lore"], default="style")
ap.add_argument("--max-idx", type=int, default=3)
ap.add_argument("--no-zip", action="store_true")
ap.add_argument("--skip", default="")
a = ap.parse_args()
skip = {s for s in a.skip.split(",") if s}
if a.no_zip: skip.add("zip")
T = Path(__file__).resolve().parent
TMP = L.REPO / "no_commit/temp"
mod_rivers = Path(a.mod) / "map/rivers.bmp"
SHA = TMP / "rivers_built.sha"

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def run(name, *args):
    t0 = time.time()
    print(f"\n=== {name} ===", flush=True)
    r = subprocess.run([sys.executable, "-X", "utf8", str(T / args[0]), *args[1:]], cwd=str(L.REPO))
    dt = time.time() - t0
    times[name] = dt
    print(f"--- {name}: exit {r.returncode}, {dt:.1f} s", flush=True)
    return r.returncode

results = {}
times = {}      # seconds per step, printed in the summary
T_START = time.time()
m = ["--mod", a.mod]
if "rivers" not in skip:
    TMP.mkdir(parents=True, exist_ok=True)
    if not SHA.exists() or SHA.read_text().strip() != sha(mod_rivers):
        shutil.copyfile(mod_rivers, TMP / "rivers.bmp.orig")       # a fresh RandomParadox export
        print("rivers.bmp is a fresh export: saved as no_commit/temp/rivers.bmp.orig")
    results["rivers"] = run("rivers", "build_rivers.py", *m, "--max-idx", str(a.max_idx))
    if results["rivers"] == 0:
        SHA.write_text(sha(mod_rivers))
steps = [("magnolia_restore", ["make_magnolia_split.py", *m, "--restore"]),
         ("startmap_restore", ["make_kytai_irakut.py", *m, "--restore"]),
         ("iberia", ["make_iberia_split.py", *m]),
         ("population", ["set_population.py", *m]),
         ("musi_enclaves", ["make_musi_enclaves.py", *m]),
         ("states", ["make_state_names.py", *m, "--mode", a.names_mode]),
         ("cities", ["make_city_names.py", *m, "--mode", a.names_mode]),
         ("countries", ["make_countries.py", *m]),
         ("ideologies", ["make_ideologies.py", *m]),
         ("rulers", ["make_rulers.py", *m]),
         ("startmap", ["make_kytai_irakut.py", *m]),
         ("magnolia_split", ["make_magnolia_split.py", *m]),
         ("casual_advisors", ["make_casual_advisors.py", *m]),
         ("generals", ["make_generals.py", *m]),
         ("casuality", ["make_casuality.py", *m]),
         ("country_focus_restore", ["make_country_focus_trees.py", *m, "--restore"]),
         ("focuses", ["make_focuses.py", *m]),
         ("kytai_defence", ["make_kytai_defence.py", *m]),
         ("gamerules", ["make_game_rules.py", *m]),
         ("leftovers", ["fix_vanilla_leftovers.py", *m]),
         ("education", ["make_education.py", *m]),
         ("kytai_economy", ["make_kytai_economy.py", *m]),
         ("kytai_unity", ["make_kytai_unity.py", *m]),
         ("splits", ["make_splits.py", *m]),
         ("alliances", ["make_alliances.py", *m]),
         ("continuous", ["make_continuous.py", *m]),
         ("terrain", ["set_terrain.py", *m]),
         ("kazualia", ["make_kazualia.py", *m]),
         ("kytai_railways", ["make_kytai_railways.py", *m]),
         ("saraykum_balance", ["make_saraykum_balance.py", *m]),
         ("kazouter", ["make_kazualia_outer.py", *m]),
         ("soviet", ["make_soviet.py", *m]),
         ("sovietmech", ["make_soviet_mech.py", *m]),
         ("techs", ["make_techs.py", *m]),
         ("starting_air", ["make_starting_air.py", *m]),
         ("naval_ai", ["make_naval_ai.py", *m]),
         ("major_forces", ["make_major_forces.py", *m]),
         ("eastern_fleet_balance", ["make_eastern_fleet_balance.py", *m]),
         ("major_power_balance", ["rebalance_major_powers.py", *m]),
         ("black_kingdom", ["make_black_kingdom.py", *m]),
         ("baku_powder_keg", ["make_baku_powder_keg.py", *m]),
         ("irakut_paths", ["make_irakut_paths.py", *m]),
         ("irakut_diplomacy", ["make_irakut_diplomacy.py", *m]),
         ("regional_focuses", ["make_regional_focuses.py", *m]),
         ("dmitrov", ["make_dmitrov.py", *m]),
         ("cossack", ["make_cossack.py", *m]),
         ("chelyaba", ["make_chelyaba.py", *m]),
         ("travinnaya", ["make_travinnaya.py", *m]),
         ("soy_republic", ["make_soy_republic.py", *m]),
         ("tyamov_reich", ["make_tyamov_reich.py", *m]),
         ("deputy_federation", ["make_deputy_federation.py", *m]),
         ("focus_expansions", ["make_focus_expansions.py", *m]),
         ("guides", ["make_guides.py", *m]),
         ("sovpictures", ["make_soviet_pictures.py", *m]),
         ("debug", ["make_debug.py", *m]),
         ("regions", ["name_regions.py", *m]),
         ("advisors", ["make_advisor_rules.py", *m]),
         ("flags", ["apply_flags.py", *m]),
         ("goals", ["make_goals.py", *m]),
         ("pictures", ["make_pictures.py", *m]),
         ("icons", ["make_icons.py", *m]),
         ("country_focus_trees", ["make_country_focus_trees.py", *m]),
         ("ktits_art", ["make_ktits_art.py", *m]),
         ("check", ["check_mod.py", *m])]
for name, args in steps:
    if name not in skip:
        results[name] = run(name, *args)
if "zip" not in skip:
    results["zip"] = run("zip", "zip_mod.py")

print("\n=== summary ===")
for k, v in results.items():
    print(f"{k:11s} {'ok' if v == 0 else 'FAILED (exit ' + str(v) + ')':22s} {times.get(k, 0):6.1f} s")
print(f"{'total':11s} {'':22s} {time.time() - T_START:6.1f} s")
sys.exit(1 if any(v for v in results.values()) else 0)

