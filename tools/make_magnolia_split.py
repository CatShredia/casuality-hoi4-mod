"""Restore or split Magnolia into TIW and X10 after the population step."""
import argparse
import re
import shutil
from pathlib import Path

import lore_data as L

parser = argparse.ArgumentParser()
parser.add_argument('--mod', default=L.DEFAULT_MOD)
parser.add_argument('--restore', action='store_true')
args = parser.parse_args()
mod = Path(args.mod)
tag, parent, state_ids = 'X10', 'TIW', (22, 285, 315, 317, 407)
capital = 315
tagfile = mod / 'common/country_tags/02_countries.txt'
backup = L.REPO / 'no_commit/temp/backup_magnolia_start'
unit_files = ('TIW_1936.txt', 'TIW_1936_nsb.txt')
division_block = re.compile(r'(?ms)^\s*division\s*=\s*\{[^{}]*?^\s*\}')

def replace_owner(sid, valid, owner):
    p = mod / f'history/states/{sid}.txt'
    raw = p.read_bytes()
    text = raw.decode('utf-8-sig')
    m = re.search(r'(?m)^(\s*owner\s*=\s*)(\w+)', text)
    assert m and m.group(2) in valid, (sid, m.group(2) if m else None)
    text = text[:m.start(2)] + owner + text[m.end(2):]
    if owner == tag:
        text = re.sub(r'(?m)^\s*add_core_of\s*=\s*X10\s*\r?\n', '\n', text)
        text = re.sub(r'(?m)^(\s*owner\s*=\s*X10[^\r\n]*\r?\n)', r'\1\t\tadd_core_of = X10\n', text, count=1)
    else:
        text = re.sub(r'(?m)^\s*add_core_of\s*=\s*X10\s*\r?\n', '\n', text)
    p.write_bytes((b'\xef\xbb\xbf' if raw.startswith(b'\xef\xbb\xbf') else b'') + text.encode('utf-8'))

tagtext = tagfile.read_text(encoding='utf-8-sig')
if args.restore:
    if re.search(r'(?m)^X10\s*=', tagtext):
        for fn in unit_files:
            src = backup / fn
            assert src.is_file(), f'missing Magnolia unit backup {src}'
            shutil.copyfile(src, mod / 'history/units' / fn)
    for sid in state_ids:
        replace_owner(sid, {parent, tag}, parent)
    tagtext = re.sub(r'(?m)^X10\s*=\s*"countries/X10\.txt"\s*\r?\n?', '', tagtext)
    # Country-tag and colour definitions are parsed as plain UTF-8 by HOI4;
    # a BOM becomes part of the first tag and makes that country disappear.
    tagfile.write_text(tagtext, encoding='utf-8')
    print('Magnolia restored')
    raise SystemExit

info = L.load_mod(mod)
assert tag not in info['tags'], 'X10 is already used'
assert all(info['states'][sid]['owner'] == parent for sid in state_ids)
assert info['states'][180]['owner'] == parent
new_provinces = {p for sid in state_ids for p in info['states'][sid]['provs']}
parent_provinces = {p for sid, state in info['states'].items()
                    if state['owner'] == parent and sid not in state_ids for p in state['provs']}
unit_changes = []
for fn in unit_files:
    original = mod / 'history/units' / fn
    raw = original.read_bytes()
    source = raw.decode('utf-8-sig').replace('\r\n', '\n')
    parts = source.split('units = {', 1)
    assert len(parts) == 2
    matches = list(division_block.finditer(parts[1]))
    assert matches, f'cannot partition divisions: {fn}'
    assert len(matches) == len(re.findall(r'(?m)^\s*division\s*=\s*\{', parts[1])), fn
    selected = {}
    for m in matches:
        loc = re.search(r'\blocation\s*=\s*(\d+)', m.group())
        assert loc, fn
        province = int(loc.group(1))
        assert province in new_provinces or province in parent_provinces, (fn, province)
        if province in new_provinces:
            selected[m.start()] = m.group()
    kept = division_block.sub(lambda m: '' if m.start() in selected else m.group(), parts[1])
    unit_changes.append((original, raw, parts[0] + 'units = {' + kept,
                         parts[0] + 'units = {\n' + '\n'.join(selected.values()) + '\n}\n'))

backup.mkdir(parents=True, exist_ok=True)
for original, raw, kept, moved in unit_changes:
    (backup / original.name).write_bytes(raw)
    original.write_text(kept, encoding='utf-8')
    original.with_name(original.name.replace(parent, tag, 1)).write_text(moved, encoding='utf-8')

for sid in state_ids:
    replace_owner(sid, {parent}, tag)
base = (mod / f"common/countries/{info['tags'][parent]}.txt").read_text(encoding='utf-8-sig')
base = re.sub(r'color\s*=\s*\{[^}]*\}', 'color = { 140 105 67 }', base, count=1)
(mod / 'common/countries/X10.txt').write_text(base, encoding='utf-8')
(mod / 'common/characters/X10.txt').write_text('characters = {\n X10_leader = { name = "нойон Тэмур Хангарский" country_leader = { ideology = steppe_khanate traits = { } expire = "1965.1.1.1" id = -1 } }\n X10_casuality_leader = { name = "Казуал-Предводитель" country_leader = { ideology = casuality_ideology traits = { } expire = "1965.1.1.1" id = -1 } }\n}\n', encoding='utf-8-sig')
(mod / 'history/countries/X10 - X10.txt').write_text(f'capital = {capital}\n' + 'set_technology = { infantry_weapons = 1 }\nset_politics = { ruling_party = neutrality last_election = "1936.1.1" election_frequency = 48 elections_allowed = no }\nset_popularities = { democratic = 10 fascism = 10 communism = 10 neutrality = 70 casuality = 0 theology = 0 }\nrecruit_character = X10_leader\nrecruit_character = X10_casuality_leader\nadd_ideas = ktits_edu_0\noob = "X10_1936"\nif = { limit = { has_dlc = "No Step Back" } set_oob = "X10_1936_nsb" }\n', encoding='utf-8')
for d in ('gfx/flags', 'gfx/flags/medium', 'gfx/flags/small'):
    shutil.copyfile(mod / d / 'TIW.tga', mod / d / 'X10.tga')
for rel in ('common/names/00_names.txt', 'portraits/998_scientist_portraits.txt'):
    p = mod / rel
    if not p.exists():
        continue
    raw = p.read_bytes()
    text = raw.decode('utf-8-sig').replace('\r\n', '\n')
    text = re.sub(r'(?ms)^X10 = \{\n.*?^\}[ \t]*\n?', '', text)
    block = re.search(r'(?ms)^TIW = \{\n.*?^\}[ \t]*(?:\n|$)', text)
    assert block, f'Magnolia names/portraits missing from {rel}'
    text = text.rstrip() + '\n' + re.sub(r'^TIW', 'X10', block.group())
    p.write_bytes((b'\xef\xbb\xbf' if raw.startswith(b'\xef\xbb\xbf') else b'') + text.encode('utf-8'))
for lang in ('russian', 'english'):
    p = mod / f'localisation/{lang}/countries_l_{lang}.yml'
    text = p.read_text(encoding='utf-8-sig')
    text = re.sub(r'(?m)^\s*X10(?:_\w+)?:\d*[^\r\n]*\r?\n', '', text)
    name = 'Хангарский улус' if lang == 'russian' else 'Khangar Ulus'
    text = text.rstrip() + '\n' + ''.join(f' X10_{group}{suffix}:0 "{name}"\n' for group in ('fascism', 'communism', 'neutrality', 'democratic', 'casuality', 'theology') for suffix in ('', '_DEF', '_ADJ'))
    text += ''.join(f' X10{suffix}:0 "{name}"\n' for suffix in ('', '_DEF', '_ADJ'))
    p.write_text(text, encoding='utf-8-sig')
colors = mod / 'common/countries/colors.txt'
text = colors.read_text(encoding='utf-8-sig')
text = re.sub(r'(?ms)^X10 = \{.*?^\}[ \t]*\n?', '', text)
colors.write_text(text.rstrip() + '\nX10 = {\n color = rgb { 140 105 67 }\n color_ui = rgb { 140 105 67 }\n}\n', encoding='utf-8')
tagfile.write_text(tagtext.rstrip() + '\n\nX10 = "countries/X10.txt"\n', encoding='utf-8')
event = mod / 'events/ktits_magnolia.txt'
event.write_text('add_namespace = ktits_magnolia\ncountry_event = { id = ktits_magnolia.1 title = ktits_magnolia.1.t desc = ktits_magnolia.1.d is_triggered_only = yes fire_only_once = yes option = { name = ktits_magnolia.1.a } }\n', encoding='utf-8')
(mod / 'common/on_actions/ktits_magnolia.txt').write_text('on_actions = { on_startup = { effect = { X10 = { country_event = { id = ktits_magnolia.1 } } } } }\n', encoding='utf-8')
entries = [('ktits_magnolia.1.t', 'Собрание улуса'), ('ktits_magnolia.1.d', 'На дорогах Первого улуса встречаются кочевники и гонцы из соседней Магнолии. Нойон Тэмур Хангарский созывает совет: теперь улусу предстоит самостоятельно решать, как жить среди гор и степей.'), ('ktits_magnolia.1.a', 'Открыть совет')]
for lang in ('russian', 'english'):
    loc = entries if lang == 'russian' else [(key, L.translit(value)) for key, value in entries]
    L.write_yml(str(mod / f'localisation/{lang}/ktits_magnolia_l_{lang}.yml'), lang, loc)
print(f'Magnolia split: X10 states {state_ids}, capital {capital}')
